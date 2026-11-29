---
title: Contributing
---

## Contributing

Contributions are welcome! Here's how you can help.

### Development Setup

```bash
# Clone the repository
git clone https://github.com/jr2804/pdf-remote-converter.git
cd pdf-remote-converter

# Install dependencies
uv sync --dev

# Install mise tasks
mise install
```

### Running Tests

```bash
mise test
```

### Code Quality

```bash
# Lint and format
mise lint
mise format

# Type check
mise type-check
```

### Pull Requests

1. Fork the repository
1. Create a feature branch (`git checkout -b feature/amazing-feature`)
1. Commit your changes (`git commit -m 'Add amazing feature'`)
1. Push to the branch (`git push origin feature/amazing-feature`)
1. Open a Pull Request

### Code Style

Please follow our [Code Style Guide](code-style.md) for all contributions.

### Testing

Ensure 100% test coverage. See our [Testing Guide](testing.md) for details.

### Documentation

Update documentation as needed. See the [Developer Guide](../index.md) for structure.
