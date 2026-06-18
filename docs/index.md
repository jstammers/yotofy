# Yotofy

A command-line tool to export a spotify playlist to a Yoto account

## Installation

Install using pip:

```bash
pip install yotofy
```

Or using uv (recommended):

```bash
uv add yotofy
```

## Quick Start

```python
import yotofy

print(yotofy.__version__)
```

### Command Line Interface

Yotofy provides a command-line interface:

```bash
# Show version
yotofy --version

# Say hello
yotofy hello World
```

## Development

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) for package management

### Setup

Clone the repository and install dependencies:

```bash
git clone https://github.com/jstammers/yotofy.git
cd yotofy
uv sync --group dev
```

### Running Tests

```bash
uv run pytest
```

### Code Quality

```bash
# Lint
uv run ruff check .

# Format
uv run ruff format .

# Type check
uv run ty check
```

### Prek Hooks

Install prek hooks:

```bash
prek install
```

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/jstammers/yotofy/blob/main/LICENSE) file for details.
