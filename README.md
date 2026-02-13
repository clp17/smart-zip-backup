# Simple Backup Manager 

A Python script to create incremental or full ZIP backups based on a configuration file (YAML or JSON).

I wrote this because I needed a quick way to archive projects while avoiding the manual exclusion of heavy and useless folders like `node_modules`, `venv`, `__pycache__`, or `.git` every single time.

## Features

* **Flexible Configuration:** Supports both YAML (recommended) and JSON.
* **Global Exclusions:** Define once what to always ignore (e.g., temporary files, build folders).
* **Local Exclusions:** Specific rules for each backup path.
* **ZIP Organization:** Ability to define a destination folder *inside* the ZIP to keep backups organized.
* **Smart Filters:** You can filter by file extension (e.g., `.py`) or include specific subfolders.
* **Robustness:** If it encounters a locked file or permission error, it logs the issue and continues without crashing.
* **Streaming:** Does not load everything into RAM; writes directly to the ZIP file (great for large backups).

## Requirements

* Python 3.6+
* `PyYAML` (Optional, only required if you want to use `.yaml` files. If you use `.json`, no external libraries are needed).

## Configuration

Create a `backup_config.yaml` (or `.json`) file in the same directory as the script.

### Example `backup_config.yaml`

```yaml
# 1. Exclusions valid for ALL backups (Global)
global_exclusion:
  - ".git"
  - "__pycache__"
  - ".DS_Store"
  - "node_modules"
  - "*.log"
  - "venv"

# 2. List of folders to back up
path_to_backup:
  # Example A: Standard Web Project Backup
  - path: "~/projects/mysite"
    destination: "Web" # (Optional) Will be placed under "Web/mysite" in the ZIP
    extensions: []     # Empty list = take everything
    exclude:           # Extra exclusions just for this path
      - "dist"
      - "tmp_uploads"

  # Example B: Selective Backup (scripts and config only)
  - path: "/home/dev/scripts"
    destination: "Tools/Scripts"
    # If the string starts with ".", it's an extension; otherwise, it's a folder to include
    extensions: 
      - ".py" 
      - ".sh"
      - "config" # Includes the entire 'config' folder if present
    exclude: ["*_test.py"]

```

> **Notes:**
> * Paths must be absolute or relative to the working directory.
> * `destination`: If omitted, the folder is placed at the root of the ZIP archive.
> * `extensions`: If you specify extensions (e.g., `.py`), only those files are saved. If you specify folder names (e.g., `static`), the entire content of those folders is included.
> 
> 

## Usage

Run the script from the command line:

```bash
# Use default config (backup_config.yaml or .json) and create a timestamped backup
python main.py

# Use a specific config file
python main.py my_config.json

# Specify the output filename
python main.py -o full_backup.zip

```

### Dry Run (Simulation)

If you want to check what would be included and where it would be placed in the ZIP without actually creating the archive (useful for testing exclusions):

```bash
python main.py --dry-run

```

## Notes

* The script **overwrites** the output file if a file with the same name specified via `-o` already exists.
* If no name is specified, it automatically generates a `backup_YYYYMMDD_HHMMSS.zip` file to avoid accidental overwrites.

## License

MIT