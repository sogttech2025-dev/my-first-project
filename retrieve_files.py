import os.path
import base64
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# --- CONFIGURATION ---
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
DOWNLOAD_FOLDER = 'gmail_attachments'
# --- END CONFIGURATION ---

def authenticate():
    """Shows basic usage of the Gmail API.
    Logs the user in and returns the API service object.
    """
    creds = None
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        
        with open('token.json', 'w') as token:
            token.write(creds.to_json())

    try:
        service = build('gmail', 'v1', credentials=creds)
        print("Authentication successful. Gmail service created.")
        return service
    except HttpError as error:
        print(f'An error occurred during authentication: {error}')
        return None

def search_messages(service, query):
    """
    Searches for messages matching the given query.
    Returns a list of message IDs.
    """
    try:
        response = service.users().messages().list(userId='me', q=query).execute()
        messages = []
        if 'messages' in response:
            messages.extend(response['messages'])
        
        while 'nextPageToken' in response:
            page_token = response['nextPageToken']
            response = service.users().messages().list(userId='me', q=query, 
                                                       pageToken=page_token).execute()
            if 'messages' in response:
                messages.extend(response['messages'])
            else:
                break
        
        print(f"Found {len(messages)} messages matching your query.")
        return messages
    except HttpError as error:
        print(f'An error occurred during search: {error}')
        return []

# --- MODIFIED FUNCTION ---
# It now accepts an 'attachment_keyword' to filter files
def download_attachments(service, message_id, attachment_keyword):
    """
    Given a message ID, downloads attachments that match the attachment_keyword.
    """
    try:
        message = service.users().messages().get(userId='me', id=message_id).execute()
        
        if not os.path.exists(DOWNLOAD_FOLDER):
            os.makedirs(DOWNLOAD_FOLDER)

        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part.get('filename') and part.get('body') and part.get('body').get('attachmentId'):
                    filename = part['filename']
                    
                    # --- THIS IS THE NEW LOGIC ---
                    # Check if the keyword is blank OR if it's found in the filename
                    # This check is case-insensitive.
                    if not attachment_keyword or attachment_keyword.lower() in filename.lower():
                        
                        print(f"  > Match found: {filename}")
                        attachment_id = part['body']['attachmentId']

                        # Get the attachment data
                        attachment = service.users().messages().attachments().get(
                            userId='me', messageId=message_id, id=attachment_id
                        ).execute()
                        
                        file_data = base64.urlsafe_b64decode(attachment['data'].encode('UTF-8'))
                        
                        # Save the file
                        path = os.path.join(DOWNLOAD_FOLDER, filename)
                        with open(path, 'wb') as f:
                            f.write(file_data)
                        print(f"    - Saved to {path}")
                    
                    else:
                        # This file doesn't match the keyword, so we skip it
                        print(f"  > Skipping: {filename} (does not match '{attachment_keyword}')")

    except HttpError as error:
        print(f'An error occurred downloading attachments: {error}')

# --- MODIFIED FUNCTION ---
def main():
    """Main function to run the retrieval process."""
    
    # 1. Authenticate and get the service object
    service = authenticate()
    if not service:
        return

    # 2. Get the EMAIL search query
    email_query = input("Enter your Gmail search keywords (e.g., 'from:boss' or 'subject:report'): ")
    
    # 3. Get the ATTACHMENT keyword (optional)
    print("\n(Optional) Enter a keyword to filter attachments by name.")
    print("e.g., '.pdf' (to get only PDFs) or 'invoice' (to get only files with 'invoice' in the name).")
    attach_keyword = input("Press Enter to download ALL attachments, or type keyword: ")

    # 4. Search for messages
    messages = search_messages(service, email_query)
    
    if not messages:
        print("No messages found. Exiting.")
        return

    # 5. Download attachments from each message
    print(f"\nStarting attachment download for {len(messages)} messages...")
    for i, message in enumerate(messages):
        message_id = message['id']
        print(f"\n--- Processing message {i+1}/{len(messages)} (ID: {message_id}) ---")
        
        # Pass the new keyword to the function
        download_attachments(service, message_id, attach_keyword)
    
    print("\n--- All done! ---")
    print(f"Check the '{DOWNLOAD_FOLDER}' folder for your files.")


# This makes the script runnable
if __name__ == '__main__':
    main()
