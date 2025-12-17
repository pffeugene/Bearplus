#!/bin/bash

# Streamlit UI Startup Script
# This script starts the Streamlit application with proper configuration

set -e  # Exit on any error

# Configuration
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_ENV=${PYTHON_ENV:-"streamlit-ui"}
PORT=${PORT:-8501}
HOST=${HOST:-"0.0.0.0"}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check Python installation
check_python() {
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is not installed. Please install Python 3.8 or higher."
        exit 1
    fi
    
    python_version=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
    log_info "Python version: $python_version"
    
    # Check if version is 3.8 or higher
    if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 8) else 1)"; then
        log_error "Python 3.8 or higher is required. Current version: $python_version"
        exit 1
    fi
}

# Check pip installation
check_pip() {
    if ! command -v pip3 &> /dev/null && ! python3 -m pip --version &> /dev/null; then
        log_error "pip is not installed. Please install pip for Python 3."
        exit 1
    fi
    log_success "pip is available"
}

# Create virtual environment if it doesn't exist
setup_virtualenv() {
    if [ ! -d ".venv" ]; then
        log_info "Creating virtual environment..."
        python3 -m venv .venv
        log_success "Virtual environment created"
    fi
    
    # Activate virtual environment
    source .venv/bin/activate
    log_info "Virtual environment activated"
}

# Install dependencies
install_dependencies() {
    log_info "Installing/updating dependencies..."
    
    if [ -f "requirements.txt" ]; then
        pip install --upgrade pip
        pip install -r requirements.txt
        log_success "Dependencies installed from requirements.txt"
    else
        log_warning "requirements.txt not found, installing basic dependencies..."
        pip install streamlit requests websocket-client
    fi
}

# Check configuration
check_configuration() {
    if [ ! -f "config.yaml" ]; then
        if [ -f "config.yaml.example" ]; then
            log_warning "config.yaml not found. Copying from example..."
            cp config.yaml.example config.yaml
            log_info "Please edit config.yaml with your settings before running in production"
        else
            log_warning "No configuration file found. Using default settings."
        fi
    fi
}

# Create necessary directories
create_directories() {
    log_info "Creating necessary directories..."
    
    directories=(
        "logs"
        "data"
        "temp"
        "uploads"
    )
    
    for dir in "${directories[@]}"; do
        if [ ! -d "$dir" ]; then
            mkdir -p "$dir"
            log_info "Created directory: $dir"
        fi
    done
}

# Set environment variables
set_environment() {
    export PYTHONPATH="${APP_DIR}:${PYTHONPATH}"
    export STREAMLIT_SERVER_PORT=$PORT
    export STREAMLIT_SERVER_HOST=$HOST
    
    # Set development flags
    if [ "${ENVIRONMENT:-development}" = "development" ]; then
        export STREAMLIT_SERVER_HEADLESS=true
        export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
        export STREAMLIT_SERVER_ENABLE_CORS=false
        export STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=false
    fi
    
    log_info "Environment variables set"
}

# Start application
start_application() {
    log_info "Starting Streamlit UI..."
    log_info "Application will be available at: http://${HOST}:${PORT}"
    log_info "Press Ctrl+C to stop the application"
    
    # Additional streamlit configurations
    STREAMLIT_ARGS=(
        --server.port $PORT
        --server.address $HOST
        --server.headless true
        --browser.gatherUsageStats false
        --theme.primaryColor "#1f77b4"
        --theme.backgroundColor "#ffffff"
        --theme.secondaryBackgroundColor "#f0f2f6"
        --theme.textColor "#262730"
    )
    
    # Add debug mode if enabled
    if [ "${DEBUG:-false}" = "true" ]; then
        STREAMLIT_ARGS+=(--logger.level debug)
        log_info "Debug mode enabled"
    fi
    
    # Run streamlit
    python3 -m streamlit run streamlit_app.py "${STREAMLIT_ARGS[@]}"
}

# Cleanup function
cleanup() {
    log_info "Cleaning up..."
    if [ -n "$VIRTUAL_ENV" ]; then
        deactivate 2>/dev/null || true
    fi
}

# Signal handlers
trap cleanup EXIT
trap 'log_info "Shutting down gracefully..."; exit 0' INT TERM

# Main execution
main() {
    log_info "Starting Streamlit UI setup..."
    log_info "Environment: ${ENVIRONMENT:-development}"
    
    check_python
    check_pip
    setup_virtualenv
    install_dependencies
    check_configuration
    create_directories
    set_environment
    
    log_success "Setup completed successfully!"
    
    # Start the application
    start_application
}

# Handle script arguments
case "${1:-start}" in
    "start")
        main
        ;;
    "dev")
        export ENVIRONMENT=development
        export DEBUG=true
        main
        ;;
    "prod")
        export ENVIRONMENT=production
        export DEBUG=false
        main
        ;;
    "check")
        log_info "Running system check..."
        check_python
        check_pip
        check_configuration
        log_success "System check completed"
        ;;
    "install")
        check_python
        check_pip
        setup_virtualenv
        install_dependencies
        ;;
    *)
        echo "Usage: $0 {start|dev|prod|check|install}"
        echo ""
        echo "Commands:"
        echo "  start  - Start the application (default)"
        echo "  dev    - Start in development mode with debug enabled"
        echo "  prod   - Start in production mode"
        echo "  check  - Run system check"
        echo "  install- Install dependencies only"
        exit 1
        ;;
esac