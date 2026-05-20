import os
import glob
from datetime import datetime
from dotenv import load_dotenv
from azure.storage.blob import BlobServiceClient

# Load environment variables from .env file
# .env is excluded from version control via .gitignore
load_dotenv()

CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
CONTAINER_NAME = os.getenv("AZURE_RAW_CONTAINER", "raw-data")
LOCAL_SCRAPER_DIR = os.getenv("LOCAL_SCRAPER_DIR", "/Users/seandwyer/Webscrapers")

if not CONNECTION_STRING:
    raise ValueError(
        "AZURE_STORAGE_CONNECTION_STRING not found in environment. "
        "Copy .env.example to .env and add your connection string."
    )

def upload_csvs():
    blob_service_client = BlobServiceClient.from_connection_string(CONNECTION_STRING)
    container_client = blob_service_client.get_container_client(CONTAINER_NAME)

    csv_files = glob.glob(os.path.join(LOCAL_SCRAPER_DIR, "*.csv"))

    if not csv_files:
        print("No CSV files found to upload")
        return

    for csv_path in csv_files:
        filename = os.path.basename(csv_path)

        # Determine retailer from filename
        if filename.startswith("currys"):
            retailer = "currys"
        elif filename.startswith("john_lewis"):
            retailer = "john_lewis"
        elif filename.startswith("laptopsdirect"):
            retailer = "laptops_direct"
        elif filename.startswith("argos"):
            retailer = "argos"
        else:
            retailer = "other"

        # Upload to folder structure: retailer/filename
        blob_name = f"{retailer}/{filename}"

        try:
            blob_client = container_client.get_blob_client(blob_name)
            with open(csv_path, "rb") as data:
                blob_client.upload_blob(data, overwrite=True)
            print(f"Uploaded: {blob_name}")
        except Exception as e:
            print(f"Failed to upload {filename}: {e}")

    print(f"Upload complete at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

if __name__ == "__main__":
    upload_csvs()