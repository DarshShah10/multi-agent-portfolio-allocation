import sys
import os

# Add the project root to Python's path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
sys.path.insert(0, project_root)

from src.agents.news_analyzer.news_analyzer_agent import NewsFetcher, NewsAnalyzer
from src.database.database_manager import DatabaseManager

# --- Agent-Specific Configuration ---
ANALYZED_NEWS_COLLECTION = "analyzed_news_headlines"
NEWS_API_CATEGORIES = [
    "business",
    "entertainment",
    "general",
    "health",
    "science",
    "sports",
    "technology"
]
COUNTRY_CODE = "us" # Fetch news for the US

def main():
    """Main execution function for the news analysis pipeline."""
    print("="*50)
    print("Starting News Headlines Fetching and Analysis Pipeline")
    print("="*50)

    # 1. Initialize components
    db_manager = DatabaseManager()
    if db_manager.db is None:
        print("[HALT] Database connection failed. Exiting pipeline.")
        return

    try:
        news_fetcher = NewsFetcher()
        news_analyzer = NewsAnalyzer(model_name='llama3.2:latest')
    except (ValueError, RuntimeError) as e:
        print(f"[HALT] {e}")
        return

    all_articles = []
    
    # 2. Fetch raw news articles for EACH category
    print(f"Fetching news for categories: {', '.join(NEWS_API_CATEGORIES)}...")
    for category in NEWS_API_CATEGORIES:
        articles_for_category = news_fetcher.get_top_headlines(
            category=category, 
            country=COUNTRY_CODE
        )
        if articles_for_category:
            # Add the category to each article for context
            for article in articles_for_category:
                article['fetched_category'] = category
            all_articles.extend(articles_for_category)
    
    if not all_articles:
        print("[HALT] No articles fetched across all categories. Stopping pipeline.")
        db_manager.close_connection()
        return

    # Remove duplicates based on article title, keeping the first one found
    unique_articles = {article['title']: article for article in all_articles}.values()
    
    print(f"\n[INFO] Fetched a total of {len(unique_articles)} unique articles. Starting analysis...")
    
    # 3. Analyze each unique article and store it in the database immediately
    success_count = 0
    fail_count = 0
    for i, article in enumerate(list(unique_articles)):
        print(f"\n--- Analyzing article {i+1}/{len(unique_articles)} from category '{article['fetched_category']}' ---")
        print(f"   Title: \"{article.get('title')}\"")
        
        analyzed_document = news_analyzer.analyze_article(
            article=article,
            fetched_category=article['fetched_category']
        )
        
        if analyzed_document:
            db_manager.save_document(
                data=analyzed_document,
                collection_name=ANALYZED_NEWS_COLLECTION
            )
            success_count += 1
        else:
            # The reason for failure is printed inside analyze_article
            fail_count += 1

    # 4. Print summary and close connection
    print("\n" + "="*50)
    print("Pipeline Finished")
    print(f"  Successfully processed and stored: {success_count} articles")
    print(f"  Failed to process: {fail_count} articles")
    print("="*50)
    
    db_manager.close_connection()

if __name__ == "__main__":
    main()