# GreenCode - Python to C Code Converter

A web-based tool that converts Python code to optimized C code with energy efficiency analysis.

## Features

- **Python to C Conversion**: Convert Python code to equivalent C code
- **Energy Analysis**: Analyze energy consumption of the converted code
- **Web Interface**: User-friendly Flask-based web UI
- **Hardcoded Examples**: Pre-optimized code snippets for common patterns
- **AST-based Conversion**: Uses Abstract Syntax Tree for accurate code transformation

## Project Structure

```
Greencode2-main/
├── app.py                  # Main Flask application
├── converter/
│   └── ast_converter.py    # Python to C AST converter
├── analyzer/
│   └── energy_analyzer.py  # Energy consumption analyzer
├── hardcoded_db.py         # Pre-defined code examples
├── templates/
│   └── index.html          # Web interface
├── static/
│   ├── script.js           # Frontend JavaScript
│   └── style.css           # Styling
└── requirements.txt        # Python dependencies
```

## Requirements

- Python 3.x
- Flask

## Installation

1. Navigate to the project directory:
```powershell
cd C:\Users\NILESH\Downloads\Greencode2-main\Greencode2-main
```

2. Install dependencies:
```powershell
pip install -r requirements.txt
```

## Running the Application

```powershell
python app.py
```

The app will start on `http://127.0.0.1:5000`

## Usage

1. Open browser and go to `http://127.0.0.1:5000`
2. Enter Python code in the input area
3. Click "Convert" to generate C code
4. View the converted C code and energy analysis

## API Endpoints

- `GET /` - Home page
- `POST /convert` - Convert Python code to C

### Convert API Request
```json
{
  "code": "print('Hello')"
}
```

### Convert API Response
```json
{
  "success": true,
  "c_code": "#include <stdio.h>\nint main() {\n    printf(\"Hello\\n\");\n    return 0;\n}",
  "analysis": {...}
}
```

## Technology Stack

- **Backend**: Flask (Python)
- **Frontend**: HTML, CSS, JavaScript
- **Conversion**: Python AST (Abstract Syntax Tree)
- **Analysis**: Custom energy analysis module

## License

MIT License
