# Streamlit UI - Project Management & Generation System

A comprehensive Streamlit-based web UI for AI-powered project management and generation, featuring real-time updates, REST API integration, and Prometheus-friendly metrics.

## Features

### Core UI Components
- **Sidebar Settings**: LLM model selection, agent parameters, system preferences with performance monitoring
- **Project Creation**: Text brief-based project initialization with templates
- **Job Monitoring**: Real-time progress tracking with WebSocket/polling fallback
- **Output Review**: Browse and manage generated PRD, architecture diagrams, code bundles, and design assets
- **Project History**: Advanced filtering, search, and pagination for project browsing
- **Admin Actions**: Batch operations, system management, and error monitoring
- **Performance Monitoring**: Real-time system metrics, cache performance, and optimization recommendations

### Performance Optimizations
- **Smart Caching**: LRU cache with TTL, memory management, and automatic cleanup
- **Lazy Loading**: Components load on demand with background processing
- **Memory Management**: Automatic cleanup of old data, bounded collections, and memory monitoring
- **WebSocket Optimization**: Connection pooling, message buffering, and efficient data structures
- **API Optimization**: Request batching, intelligent polling, and response caching
- **UI Performance**: Progressive loading, minimized re-renders, and optimized data flow

### Real-time Features
- **WebSocket Integration**: Live status updates and log streaming with memory optimization
- **Polling Fallback**: Automatic fallback when WebSocket is unavailable
- **Progress Tracking**: Real-time progress bars and status updates
- **Live Logs**: Streaming log output with auto-scroll and memory management

### Backend Integration
- **REST API Client**: Complete integration with backend endpoints with retry logic
- **Authentication**: Support for username/password and API key authentication
- **Error Handling**: Robust error handling with retry logic and user feedback
- **Batch Operations**: Support for bulk project launches and management

### Monitoring & Analytics
- **Metrics Collection**: Prometheus-compatible metrics tracking with performance monitoring
- **Performance Dashboard**: Real-time system metrics, cache statistics, and optimization alerts
- **User Activity**: Page views, user actions, and session tracking with performance analysis
- **System Health**: Connection status, WebSocket health, and error monitoring with recommendations

## Quick Start

### Prerequisites
- Python 3.8 or higher
- pip package manager
- Backend API server (optional - mock data available)

### Installation

1. **Clone and setup**:
   ```bash
   git clone <repository>
   cd streamlit-ui
   ```

2. **Run the setup script**:
   ```bash
   ./run.sh install
   ```

3. **Start the application**:
   ```bash
   ./run.sh start
   ```

   For development mode:
   ```bash
   ./run.sh dev
   ```

4. **Access the UI**:
   Open your browser to `http://localhost:8501`

### Manual Installation

If you prefer manual setup:

1. **Create virtual environment**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure application**:
   ```bash
   cp config.yaml.example config.yaml
   # Edit config.yaml with your settings
   ```

4. **Run the application**:
   ```bash
   streamlit run streamlit_app.py --server.port 8501 --server.address 0.0.0.0
   ```

## Configuration

### Environment Variables

Key environment variables for configuration:

```bash
# Backend API settings
BACKEND_URL=http://localhost:8000
WEBSOCKET_URL=ws://localhost:8000

# Authentication
AUTH_ENABLED=true
API_KEY_REQUIRED=false
SESSION_TIMEOUT=3600

# UI Settings
UI_THEME=light
ENABLE_METRICS=true
ENABLE_BATCH_OPERATIONS=true

# Performance
POLLING_INTERVAL=5
WEBSOCKET_RECONNECT_INTERVAL=5
MAX_FILE_SIZE_MB=100
```

### Configuration File

Edit `config.yaml` for detailed configuration:

```yaml
backend:
  base_url: "http://localhost:8000"
  timeout: 30
  retry_attempts: 3

auth:
  enabled: true
  session_timeout: 3600

ui:
  theme:
    primary_color: "#1f77b4"
  features:
    real_time_updates: true
    batch_operations: true
    admin_actions: true

realtime:
  websocket:
    enabled: true
    reconnect_interval: 5
  polling:
    enabled: true
    interval: 5
```

## Usage Guide

### 1. Authentication

- **Username/Password**: Use your credentials to login
- **API Key**: Enter your API key for quick access
- **Demo Mode**: Mock authentication available when backend is unavailable

### 2. Sidebar Configuration

**LLM Settings**:
- Select from GPT-4, Claude 3, or local models
- Adjust temperature and max tokens
- Configure provider-specific parameters

**Agent Settings**:
- Choose from Software Engineer, Project Manager, UI Designer, or Data Analyst templates
- Configure agent temperature and iteration limits
- Select available tools for the agent

**System Preferences**:
- Set default priority levels
- Configure update frequency
- Enable/disable notifications

### 3. Project Creation

**Basic Project**:
1. Enter project name and description
2. Provide detailed project brief
3. Set priority level
4. Configure expected outputs
5. Add optional tags and deadline

**Quick Templates**:
- Web Application
- Mobile App
- AI/ML Project
- API Service
- E-commerce Platform

**Batch Creation**:
1. Go to Admin Actions → Batch Operations
2. Enter multiple project briefs (one per line)
3. Set priority level
4. Launch batch

### 4. Job Monitoring

**Real-time Tracking**:
- View all active jobs with progress bars
- Monitor job status (Pending, Running, Completed, Failed)
- Access detailed logs with auto-scroll
- Control individual jobs (start, pause, cancel)

**Live Updates**:
- WebSocket connection status indicator
- Automatic polling fallback
- Real-time log streaming
- Progress notifications

### 5. Output Review

**Project Outputs**:
- Browse completed outputs by project
- Preview PRDs, architecture diagrams, code bundles
- Download individual files or entire project bundles
- Filter outputs by type and status

**File Management**:
- View code with syntax highlighting
- Preview images and documents
- Download outputs in various formats
- Clean up old outputs

### 6. Project History

**Search & Filter**:
- Search by project name or description
- Filter by status, priority, creator
- Date range filtering
- Output type filtering

**Project Management**:
- View detailed project information
- Duplicate, edit, or resume projects
- Delete projects with confirmation
- Export project data

### 7. Admin Actions

**Batch Operations**:
- Launch multiple projects simultaneously
- Monitor batch progress
- Cancel batch operations

**System Management**:
- Clear all caches
- Generate system reports
- Clean up old projects
- Monitor recent errors

**Error Monitoring**:
- View recent system errors
- Analyze error patterns
- Export error logs

## API Integration

### REST API Endpoints

The UI integrates with these backend endpoints:

```
# Authentication
POST /auth/login
POST /auth/logout
POST /auth/refresh

# Projects
GET /api/projects
POST /api/projects
GET /api/projects/{id}
PUT /api/projects/{id}
DELETE /api/projects/{id}

# Jobs
GET /api/jobs
POST /api/jobs
GET /api/jobs/{id}
POST /api/jobs/{id}/start
POST /api/jobs/{id}/pause
DELETE /api/jobs/{id}
GET /api/jobs/{id}/logs

# Batch Operations
POST /api/batch/launch
GET /api/batch/{batch_id}
```

### WebSocket Channels

Real-time updates via WebSocket:

```
# Job Status Updates
job.status - Job progress and status changes
job.logs - Real-time log streaming
job.progress - Detailed progress updates

# Project Updates
project.updates - Project status changes

# System Notifications
system.notifications - General system messages
error.alerts - Error alerts and warnings
```

### Error Handling

Robust error handling includes:
- **Retry Logic**: Automatic retry with exponential backoff
- **Connection Recovery**: WebSocket reconnection with fallback
- **User Feedback**: Clear error messages and status indicators
- **Graceful Degradation**: Fallback to polling when real-time unavailable

## Monitoring & Metrics

### Prometheus Metrics

The application exposes Prometheus-compatible metrics at `/metrics`:

```
# Application metrics
streamlit_app_app_start_total
streamlit_app_projects_created_total
streamlit_app_jobs_completed_total

# Performance metrics
streamlit_app_api_request_duration_avg
streamlit_app_api_errors_total

# Real-time metrics
streamlit_app_websocket_connections_total
streamlit_app_websocket_active_connections
```

### Dashboard Metrics

Built-in dashboard shows:
- **Performance**: API response times, success rates
- **Activity**: Page views, user actions, project statistics
- **Real-time**: Connection status, WebSocket health
- **Errors**: Error rates, failure patterns

### Metrics Collection

Automatic collection of:
- User session data
- API request/response metrics
- Job execution statistics
- System performance data
- Error tracking and analysis

## Development

### Project Structure

```
streamlit_ui/
├── components/          # UI components
│   ├── sidebar.py      # Sidebar configuration
│   ├── project_creation.py
│   ├── job_monitoring.py
│   ├── output_review.py
│   └── project_history.py
├── services/           # Backend integration
│   ├── auth_service.py
│   ├── rest_client.py
│   ├── websocket_client.py
│   └── metrics_service.py
├── utils/             # Utilities
│   ├── config.py
│   └── constants.py
├── pages/             # Page components
└── assets/            # Static assets

streamlit_app.py       # Main application
config.yaml           # Configuration
requirements.txt      # Dependencies
run.sh               # Startup script
```

### Adding New Components

1. Create component in `components/` directory
2. Add routing logic in main application
3. Include in page navigation
4. Add metrics tracking if applicable

### Extending API Integration

1. Add new methods to `rest_client.py`
2. Update endpoint constants in `constants.py`
3. Add error handling and retry logic
4. Include metrics tracking

### Custom Themes

Modify theme in configuration:

```yaml
ui:
  theme:
    primary_color: "#your-color"
    background_color: "#your-bg-color"
    text_color: "#your-text-color"
```

## Troubleshooting

### Common Issues

**Connection Errors**:
- Check backend URL in configuration
- Verify backend server is running
- Check firewall/network settings

**WebSocket Issues**:
- Verify WebSocket URL is correct
- Check proxy/WebSocket support
- Application will fallback to polling automatically

**Authentication Problems**:
- Verify credentials or API key
- Check session timeout settings
- Clear browser cache and retry

**Performance Issues**:
- Reduce update frequency
- Increase polling interval
- Check network latency

### Debug Mode

Enable debug mode for detailed logging:

```bash
./run.sh dev
# or
export DEBUG=true
streamlit run streamlit_app.py --logger.level debug
```

### Logs

Application logs are written to:
- Console output (when running directly)
- `logs/streamlit_ui.log` (when file logging enabled)

### Health Check

Test backend connectivity:

```python
# In the application, sidebar shows connection status
# Or use the health check endpoint
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make changes with proper testing
4. Submit a pull request

### Code Style

- Follow PEP 8 for Python code
- Use type hints where possible
- Add docstrings for functions/classes
- Include error handling

### Testing

- Test with mock backend first
- Verify WebSocket fallback works
- Check metrics collection
- Validate error handling

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Check the troubleshooting section
- Review configuration examples
- Test with mock services first
- Check logs for detailed error information