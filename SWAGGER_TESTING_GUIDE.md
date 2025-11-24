# Testing `/handle-chat-request` in Swagger UI

## Quick Start

1. **Start the server:**
   ```powershell
   uv run uvicorn server:app --host 0.0.0.0 --port 5000 --reload
   ```

2. **Open Swagger UI:**
   Navigate to: http://localhost:5000/docs

3. **Find the endpoint:**
   - Look for the "Chat Requests" section
   - Find `POST /handle-chat-request`
   - Click on it to expand

## Step-by-Step Testing

### Step 1: Open the Endpoint
- In Swagger UI, scroll to find `/handle-chat-request`
- Click on the endpoint to expand it
- You'll see the description, parameters, and example

### Step 2: Click "Try it out"
- Click the blue "Try it out" button
- This enables the form fields for testing

### Step 3: Upload Files
- **file1**: Click "Choose File" and select any file (e.g., `test_files/test1.txt`)
- **file2**: Click "Choose File" and select any file (e.g., `test_files/test2.txt`)
- **some_string**: Enter a text string (e.g., "Please process these files")

### Step 4: Execute
- Click the blue "Execute" button
- The request will be sent to the server

### Step 5: View Response
- Scroll down to see the response
- You should see:
  - **Response Code**: 200
  - **Response Body**: JSON with file details:
    ```json
    {
      "filename_1": "test1.txt",
      "content_type_1": "text/plain",
      "filename_2": "test2.txt",
      "content_type_2": "text/plain",
      "received_string": "Please process these files"
    }
    ```

## Test Scenarios

### ✅ Valid Request
- **file1**: Any file (text, image, PDF, etc.)
- **file2**: Any file
- **some_string**: Any non-empty string
- **Expected**: 200 OK with file metadata

### ❌ Missing file1
- **file1**: (leave empty)
- **file2**: Any file
- **some_string**: Any string
- **Expected**: 422 Validation Error

### ❌ Missing file2
- **file1**: Any file
- **file2**: (leave empty)
- **some_string**: Any string
- **Expected**: 422 Validation Error

### ❌ Missing string
- **file1**: Any file
- **file2**: Any file
- **some_string**: (leave empty)
- **Expected**: 422 Validation Error

## Tips

1. **Use sample files**: Test files are available in `test_files/` directory
2. **Try different file types**: Test with text files, images, PDFs, etc.
3. **Check content types**: The response shows the detected content type
4. **View schema**: Click "Schema" to see the response model structure

## Troubleshooting

### "Try it out" button not working
- Make sure JavaScript is enabled in your browser
- Try refreshing the page

### Files not uploading
- Make sure you're clicking "Choose File" (not typing)
- Check that files exist and are accessible

### 422 Validation Error
- Ensure all three fields are filled:
  - file1 (required)
  - file2 (required)
  - some_string (required, non-empty)

### Server not responding
- Check that the server is running on port 5000
- Verify no other application is using port 5000
- Check server logs for errors

## Alternative: Use ReDoc

You can also view the API documentation in ReDoc:
- Navigate to: http://localhost:5000/redoc
- ReDoc provides a different interface for viewing API documentation

