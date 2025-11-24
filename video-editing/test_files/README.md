# Test Files for Swagger UI

This directory contains sample files you can use to test the `/handle-chat-request` endpoint in Swagger UI.

## Usage

1. Start the server:
   ```powershell
   uv run uvicorn server:app --host 0.0.0.0 --port 5000 --reload
   ```

2. Open Swagger UI:
   ```
   http://localhost:5000/swagger
   ```

3. Find the `/handle-chat-request` endpoint and click "Try it out"

4. Upload files:
   - Click "Choose File" for `file1` and select a file
   - Click "Choose File" for `file2` and select a file
   - Enter a string in the `some_string` field

5. Click "Execute" to test the endpoint

## Sample Files

You can use any files on your system, or create simple test files:

**test1.txt:**
```
This is a test file for file1.
```

**test2.txt:**
```
This is a test file for file2.
```

Or use any existing files like images, PDFs, etc.

