# LLM-Powered File System Assistant

An AI-powered recruiting and resume screening assistant built with Python and the Google Gemini API (`google-genai`). It equips Gemini with local file system tools to read, list, search, and write resume summaries in `resumes/` and `output/`.

## Project Structure

```text
.
├── fs_tools.py              # Core file system tools (read, list, write, search)
├── llm_file_assistant.py    # Gemini LLM integration (--demo and interactive modes)
├── requirements.txt         # Python dependencies
├── resumes/                 # Sample resume PDFs (10 candidate resumes)
├── output/                  # Generated summary Markdown files
└── PROBLEM_STATEMENT.md     # Assignment specification
```

## Features

### Core File System Tools (`fs_tools.py`)
- `read_file(filepath: str) -> dict`: Extracts text and metadata from `.pdf`, `.txt`, and `.docx` files (using `pypdf` with `pymupdf` fallback for PDFs, and `python-docx` for DOCX files).
- `list_files(directory: str, extension: str | None = None) -> list`: Lists files in a directory with optional extension filtering and metadata (`name`, `path`, `size_bytes`, `modified_date`).
- `write_file(filepath: str, content: str) -> dict`: Writes UTF-8 text to a file, automatically creating parent directories and returning status and `bytes_written`.
- `search_in_file(filepath: str, keyword: str) -> dict`: Performs case-insensitive keyword searches and returns match counts with surrounding context snippets.

### LLM Integration (`llm_file_assistant.py`)
- Uses Gemini Automatic Function Calling (AFC) with all four `fs_tools` functions.
- Supports automatic fallback across Gemini models (`gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`, `gemini-3.8-flash`, `gemini-3.7-flash`, `gemini-3.6-flash`, `gemini-3.5-flash`) on transient errors or unavailable models, preserving conversation history in interactive mode.
- Prompts the user interactively to enter queries in the terminal.

## Setup

1. **Create and activate a virtual environment** (recommended):
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**:
   Create a `.env` file in the project root with your Gemini API key:
   ```env
   GEMINI_API_KEY=your_gemini_api_key_here
   ```
   Optionally override the primary model (defaults to `gemini-3.5-flash-lite`):
   ```env
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```

## Usage

Start the assistant and enter your queries when prompted:
```bash
python llm_file_assistant.py
```

Example queries you can enter at the prompt:
- `Read all resumes in the resumes folder`
- `Find resumes mentioning Python experience`
- `Create a summary file for resume_john_doe.pdf`

Type `exit` or `quit` (or press `Ctrl+C` / `Ctrl+D`) to end the session.
