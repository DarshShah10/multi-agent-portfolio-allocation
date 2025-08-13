import os
import pymongo
from pymongo.mongo_client import MongoClient
from pymongo.server_api import ServerApi
from dotenv import load_dotenv

class DatabaseManager:
    """
    A singleton-like class to manage a single connection to MongoDB for the application.
    """
    _instance = None

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(DatabaseManager, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        # This prevents re-initializing if an instance already exists
        if hasattr(self, 'client') and self.client:
            return

        load_dotenv()
        self.uri = os.getenv("MONGO_URI")
        self.db_name = os.getenv("MONGO_DB_NAME")

        if not self.uri or not self.db_name:
            raise ValueError("MONGO_URI and MONGO_DB_NAME must be set in the .env file.")

        try:
            # Note: For localhost, server_api is not strictly needed but doesn't hurt.
            # It's required for Atlas SRV connection strings.
            self.client = MongoClient(self.uri, server_api=ServerApi('1'))
            self.client.admin.command('ping')
            print("[OK] MongoDB Connection Successful: Pinged your deployment.")
            self.db = self.client[self.db_name]
        except Exception as e:
            print(f"[ERROR] Could not connect to MongoDB: {e}")
            self.client = None
            self.db = None

    def save_document(self, data: dict, collection_name: str):
        """
        Saves a document to a specified collection (table).
        The collection will be created if it doesn't exist.
        """
        # --- CRITICAL FIX APPLIED HERE ---
        # The error "NotImplementedError" requires this explicit check against None.
        if self.db is None:
            print("[ERROR] Cannot save document, no database connection.")
            return None

        try:
            collection = self.db[collection_name]
            result = collection.insert_one(data)
            print(f"[INFO] Document saved to collection '{collection_name}' with ID: {result.inserted_id}")
            return result.inserted_id
        except Exception as e:
            print(f"[ERROR] Error saving to MongoDB collection '{collection_name}': {e}")
            return None

    def close_connection(self):
        """ Closes the connection to the database. """
        if self.client:
            self.client.close()
            print("[INFO] MongoDB connection closed.")