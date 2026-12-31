# Quick Tasks

Quick Open task picker with fuzzy search, MRU (Most Recently Used) sorting, `dependsOn` dependency chains, and a default build shortcut for [Winc](https://winc.si), backed by `.winc/run.json`.

## Features

- **Fuzzy Task Picker**: Open the task list via Quick Open (`task `) or `Shift+Cmd+R` (`Ctrl+Shift+R` on Linux/Windows).
- **MRU Sorting**: Recently executed tasks automatically float to the top per workspace.
- **Task Dependencies**: Supports `dependsOn` (string or list of task names) with cycle detection.
- **Default Build Shortcut**: Run your default build task immediately with `Shift+Cmd+B` (`Ctrl+Shift+B` on Linux/Windows).
- **Zero Third-Party Dependencies**: Uses only the Python 3 standard library and parses JSONC (comments and trailing commas).

## Requirements

- **Python 3** (`python3` available in `PATH`)
  - **macOS**: Pre-installed or `brew install python`
  - **Linux**: `sudo apt install python3` (or your distro's package manager)
  - **Windows**: Install from [python.org](https://www.python.org/downloads/) and ensure `python3` is on `PATH`

## Configuration (`.winc/run.json`)

Create `.winc/run.json` in your project root:

```jsonc
{
  "configurations": [
    {
      "name": "deps:install",
      "command": "npm",
      "args": ["install"]
    },
    {
      "name": "app:build",
      "command": "npm",
      "args": ["run", "build"],
      "dependsOn": ["deps:install"],
      "isDefault": true
    },
    {
      "name": "app:dev",
      "command": "npm",
      "args": ["run", "dev"],
      "cwd": "packages/web",
      "env": {
        "NODE_ENV": "development"
      }
    }
  ]
}
```

### Default Build Task Resolution

When running **Run Build Task** (`Shift+Cmd+B` / `Ctrl+Shift+B`), Quick Tasks selects the target in this order:

1. First task with `"isDefault": true` (or `"group": { "kind": "build", "isDefault": true }`).
2. First task with `"group": "build"` (or `"group": { "kind": "build" }`).
3. First task whose `name` contains `"build"` (case-insensitive).
4. First task in `configurations`.

## Shortcuts

| Action | macOS | Linux / Windows |
| :--- | :--- | :--- |
| Open Quick Tasks picker | `Shift+Cmd+R` | `Ctrl+Shift+R` |
| Run default build task | `Shift+Cmd+B` | `Ctrl+Shift+B` |

## Permissions

- `process`: Runs `python3` to read `.winc/run.json` and execute the selected task in Winc's terminal.

## License

MIT
