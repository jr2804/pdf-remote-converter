# Contributing

Contributions are welcome! Here's how you can help.

## Development Setup

```bash
# Clone the repository
git clone https://github.com/Jan.Reimes/pdf-remote-converter.git
cd pdf-remote-converter

# Install dependencies
uv sync --dev

# Install mise tasks
mise install
```

## Running Tests

```bash
mise test
```

## Code Quality

```bash
# Lint and format
mise lint
mise format

# Type check
mise type-check
```

## Pull Requests

1. Fork the repository
1. Create a feature branch (`git checkout -b feature/amazing-feature`)
1. Commit your changes (`git commit -m 'Add amazing feature'`)
1. Push to the branch (`git push origin feature/amazing-feature`)
1. Open a Pull Request
