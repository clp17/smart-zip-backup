import os
import sys
import json
import argparse
import zipfile
import fnmatch
import datetime
from typing import List, Dict, Optional

# Try to import PyYAML, handle error if not installed
try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False

class BackupManager:
    def __init__(self, config_path: str, output_path: str = None, dry_run: bool = False):
        self.config_path = config_path
        self.output_path = output_path
        self.dry_run = dry_run
        self.config = {}
        self.global_excludes = []  # New list for global exclusions
        self.stats = {"added": 0, "excluded": 0, "errors": 0}

    def load_config(self):
        """Load and validate the configuration file (JSON or YAML)."""
        if not os.path.exists(self.config_path):
            print(f"[ERROR] Configuration file not found: {self.config_path}")
            sys.exit(1)

        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                if self.config_path.lower().endswith('.json'):
                    self.config = json.load(f)
                elif self.config_path.lower().endswith(('.yaml', '.yml')):
                    if not YAML_AVAILABLE:
                        print("[ERROR] PyYAML is not installed. Run 'pip install pyyaml'")
                        sys.exit(1)
                    self.config = yaml.safe_load(f)
                else:
                    try:
                        self.config = json.load(f)
                    except:
                        if YAML_AVAILABLE:
                            f.seek(0)
                            self.config = yaml.safe_load(f)
                        else:
                            raise ValueError("Unrecognized format.")
        except Exception as e:
            print(f"[ERROR] Unable to read configuration file: {e}")
            sys.exit(1)

        # Validazione Semantica
        if "path_to_backup" not in self.config or not isinstance(self.config["path_to_backup"], list):
            print("[ERROR] The configuration file must contain a 'path_to_backup' list.")
            sys.exit(1)
        
        # Caricamento Global Exclusions (opzionale, default lista vuota)
        self.global_excludes = self.config.get("global_exclusion", [])
        if not isinstance(self.global_excludes, list):
            print("[WARN] 'global_exclusion' should be a list. It will be ignored.")
            self.global_excludes = []

    def _generate_output_filename(self):
        if self.output_path:
            return self.output_path
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"backup_{timestamp}.zip"

    def _should_include(self, filename: str, relative_path: str, extensions: List[str], effective_excludes: List[str]) -> bool:
        """
        Determine whether to include the file.
        extensions: can contain extensions (".py") OR folders ("static").
        """
        
        # 1. EXCLUSION CHECK (Absolute priority)
        # If a file is excluded globally or locally, exclusion always wins.
        for pattern in effective_excludes:
            if fnmatch.fnmatch(filename, pattern):
                return False
            if fnmatch.fnmatch(relative_path, pattern):
                return False

        # 2. If extensions is empty, include everything (default behavior)
        if not extensions:
            return True

        # 3. Logical separation: Extensions vs Folders
        # - Extensions: start with "." (e.g. .py)
        # - Folders: everything else (e.g. assets)
        allowed_exts = [e.lower() for e in extensions if e.startswith('.')]
        allowed_folders = [e for e in extensions if not e.startswith('.')]

        # Check A: Does it match the extension?
        _, ext = os.path.splitext(filename)
        if ext.lower() in allowed_exts:
            return True

        # Check B: Is the file inside one of the allowed folders?
        # Use os.path.normpath to handle separators (/ or \)
        norm_rel_path = os.path.normpath(relative_path)
        
        for folder in allowed_folders:
            norm_folder = os.path.normpath(folder)
            # Check if the path starts with "folder/" or is exactly "folder"
            # Add os.sep to avoid "img" matching "img_backup"
            if norm_rel_path.startswith(norm_folder + os.sep) or norm_rel_path == norm_folder:
                return True

        # If not a valid extension AND not in a valid folder -> Exclude
        return False

    def run_backup(self):
        self.load_config()
        output_zip_name = self._generate_output_filename()

        print(f"--- Starting Backup ---")
        print(f"Config: {self.config_path}")
        if self.global_excludes:
            print(f"Global exclusions active: {self.global_excludes}")
        print(f"Output: {output_zip_name} {'(DRY RUN)' if self.dry_run else ''}")
        print("-" * 30)

        zip_context = zipfile.ZipFile(output_zip_name, 'w', zipfile.ZIP_DEFLATED) if not self.dry_run else None

        try:
            for entry in self.config['path_to_backup']:
                base_path = entry.get('path')
                base_path = os.path.expanduser(base_path)
                
                extensions = entry.get('extensions', [])
                local_excludes = entry.get('exclude', [])
                
                # --- NEW PARAMETER ---
                # Allows specifying a "container" folder inside the ZIP
                dest_folder = entry.get('destination', "") 
                # -----------------------

                effective_excludes = self.global_excludes + local_excludes

                if not os.path.exists(base_path):
                    print(f"[ERRORE] Path non trovato: {base_path}")
                    self.stats["errors"] += 1
                    continue

                folder_name = os.path.basename(os.path.normpath(base_path))
                print(f"\nProcessing: {base_path} -> ZIP: {os.path.join(dest_folder, folder_name)}")
                
                for root, dirs, files in os.walk(base_path):
                    # Filter out directories that match any exclude pattern
                    dirs[:] = [d for d in dirs if not any(fnmatch.fnmatch(d, pat) for pat in effective_excludes)]

                    for file in files:
                        abs_file_path = os.path.join(root, file)
                        # Calculate the path relative to the source folder
                        rel_path_from_source = os.path.relpath(abs_file_path, start=base_path)
                        
                        # --- ZIP PATH CREATION LOGIC ---
                        # 1. If 'destination' exists, use it as a prefix (e.g. "Desktop")
                        # 2. Then put the original folder name (e.g. "Expense Notes")
                        # 3. Then the file (e.g. "invoice.pdf")
                        if dest_folder:
                            zip_arcname = os.path.join(dest_folder, folder_name, rel_path_from_source)
                        else:
                            zip_arcname = os.path.join(folder_name, rel_path_from_source)
                        # ----------------------------------------

                        if self._should_include(file, rel_path_from_source, extensions, effective_excludes):
                            try:
                                if not self.dry_run:
                                    zip_context.write(abs_file_path, arcname=zip_arcname)
                                print(f"  [+] Added: {zip_arcname}")
                                self.stats["added"] += 1
                            except OSError as e:
                                print(f"  [ERR] I/O error on {file}: {e}")
                                self.stats["errors"] += 1

        except KeyboardInterrupt:
            print("\n[!] Interrupted by user.")
            if zip_context: 
                zip_context.close()
                os.remove(output_zip_name)
            sys.exit(1)
        finally:
            if zip_context:
                zip_context.close()

        print("-" * 30)
        print(f"Backup completed.")
        print(f"Files added: {self.stats['added']}")
        print(f"Files excluded: {self.stats['excluded']}")
        print(f"Errors: {self.stats['errors']}")
        if not self.dry_run:
            print(f"Archive: {os.path.abspath(output_zip_name)}")

def main():
    parser = argparse.ArgumentParser(description="ZIP Backup script with Global Exclusions.")
    parser.add_argument("config", nargs='?', help="Configuration file (YAML/JSON).")
    parser.add_argument("-o", "--output", help="Output ZIP file name.")
    parser.add_argument("--dry-run", action="store_true", help="Simulation.")

    args = parser.parse_args()

    config_file = args.config
    if not config_file:
        defaults = ["backup_config.yaml", "backup_config.json"]
        for d in defaults:
            if os.path.exists(d):
                config_file = d
                break
        
        if not config_file:
            print("No config file found (default: backup_config.yaml/json).")
            sys.exit(1)

    manager = BackupManager(config_file, args.output, args.dry_run)
    manager.run_backup()

if __name__ == "__main__":
    main()