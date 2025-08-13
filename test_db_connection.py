import os
import sys
from datetime import datetime

# Add the project's 'src' directory to the Python path
project_root = os.path.abspath(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(project_root, 'src'))

from database.database_manager import DatabaseManager

TEST_COLLECTION_NAME = "connection_tests" 

def run_test():
    print("="*50)
    print("[INFO] Starting MongoDB Connection Test...")
    print("="*50)

    print("\n[Step 1/4] Attempting to connect to MongoDB...")
    db_manager = DatabaseManager()

    if not db_manager.client:
        print("\n[FAIL] TEST FAILED: Could not establish a connection. Please check:")
        print("   - Your MONGO_URI in the .env file.")
        print("   - Your internet connection and any firewalls/VPNs.")
        print("   - The IP Access List in your MongoDB Atlas settings.")
        return

    print("[OK] Connection successful!")

    test_document = {
        "test_name": "Simple Connection Test",
        "message": "If you can read this, the insert worked!",
        "timestamp": datetime.utcnow()
    }
    print("\n[Step 2/4] Preparing to insert a test document...")
    print(f"   - Data: {test_document}")

    print(f"\n[Step 3/4] Inserting document into '{TEST_COLLECTION_NAME}' collection...")
    inserted_id = db_manager.save_document(
        data=test_document, 
        collection_name=TEST_COLLECTION_NAME
    )

    if not inserted_id:
        print("\n[FAIL] TEST FAILED: Document insertion failed.")
        db_manager.close_connection()
        return

    print("[OK] Insertion successful!")

    print(f"\n[Step 4/4] Attempting to read the document back from the database...")
    try:
        collection = db_manager.db[TEST_COLLECTION_NAME]
        retrieved_document = collection.find_one({"_id": inserted_id})

        if retrieved_document:
            print("[OK] Read successful!")
            print("   - Retrieved Document:", retrieved_document)
            print("\n" + "*"*52)
            print("*  DATABASE TEST PASSED! Your connection is working. *")
            print("*"*52)
        else:
            print("\n[FAIL] TEST FAILED: Could not find the document that was just inserted.")

    except Exception as e:
        print(f"\n[FAIL] TEST FAILED: An error occurred while trying to read the document: {e}")

    finally:
        db_manager.close_connection()

if __name__ == "__main__":
    run_test()