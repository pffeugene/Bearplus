# Contributing Guidelines

Thank you for considering contributing to this project!

## Development Setup

1. Clone the repository
2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install development dependencies:
   ```bash
   make install-dev
   ```

## Code Style

This project follows these style guidelines:

- **PEP 8** for Python code style
- **Black** for code formatting (line length: 88)
- **isort** for import sorting
- **Type hints** for all function signatures
- **Docstrings** for all public functions and classes

## Before Submitting

Before submitting a pull request, ensure:

1. All tests pass:
   ```bash
   make test
   ```

2. Code is properly formatted:
   ```bash
   make format
   ```

3. Linting passes:
   ```bash
   make lint
   ```

4. Type checking passes:
   ```bash
   make type-check
   ```

## Commit Messages

Write clear, descriptive commit messages:

- Use the imperative mood ("Add feature" not "Added feature")
- Keep the first line under 50 characters
- Add a blank line before the detailed description
- Reference issues and pull requests when relevant

Example:
```
Add user authentication feature

- Implement JWT token generation
- Add login and logout endpoints
- Include password hashing with bcrypt

Closes #123
```

## Pull Request Process

1. Create a feature branch from `main`
2. Make your changes
3. Add or update tests as needed
4. Update documentation if necessary
5. Ensure all checks pass
6. Submit a pull request with a clear description

## Testing

- Write unit tests for new features
- Maintain or improve code coverage
- Use descriptive test names
- Follow the Arrange-Act-Assert pattern

## Questions?

Feel free to open an issue for any questions or concerns.
