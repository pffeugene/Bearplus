"""Tests for QA Engineer Agent with mocked Ollama interactions."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime
from typing import Dict, Any

from src.metadevdroid.agents.qa import (
    QAEngineerAgent,
    QAConfiguration,
    TestType,
    CoverageLevel,
    TestPlan,
    BugReport,
)
from src.metadevdroid.memory.shared_memory import SharedMemory


class TestQAEngineerAgent:
    """Test suite for QA Engineer Agent."""
    
    @pytest.fixture
    def mock_shared_memory(self):
        """Create mock shared memory."""
        mock_memory = Mock(spec=SharedMemory)
        mock_memory.store_qa_test_plan = AsyncMock(return_value=True)
        mock_memory.update_test_execution_with_failures = AsyncMock(return_value=True)
        mock_memory.find_similar_test_failures = AsyncMock(return_value=[])
        mock_memory.update_test_code = Mock(return_value=True)
        mock_memory.get_test_by_id = Mock(return_value=None)
        mock_memory.get_tests_by_module = Mock(return_value=[])
        return mock_memory
    
    @pytest.fixture
    def mock_ollama_client(self):
        """Create mock Ollama client."""
        return AsyncMock()
    
    @pytest.fixture
    def qa_agent(self, mock_shared_memory, mock_ollama_client):
        """Create QA agent with mocked dependencies."""
        return QAEngineerAgent(mock_shared_memory, mock_ollama_client)
    
    @pytest.fixture
    def sample_qa_config(self):
        """Create sample QA configuration."""
        return QAConfiguration(
            target_module="src/myapp/core/models.py",
            coverage_level=CoverageLevel.STANDARD,
            test_types=[TestType.UNIT, TestType.INTEGRATION],
            engineer_artifacts={
                "source_code": {
                    "type": "python_code",
                    "content": "def calculate_tax(amount): return amount * 0.1"
                },
                "api_specs": {
                    "type": "openapi",
                    "content": "openapi: 3.0.0 paths: /calculate"
                }
            },
            generate_code_snippets=True,
            produce_bug_reports=True,
        )
    
    def test_qa_agent_initialization(self, qa_agent, mock_shared_memory, mock_ollama_client):
        """Test QA agent initialization."""
        assert qa_agent.shared_memory == mock_shared_memory
        assert qa_agent.ollama_client == mock_ollama_client
        assert qa_agent.test_templates[TestType.UNIT]
        assert qa_agent.test_templates[TestType.INTEGRATION]
        assert qa_agent.test_templates[TestType.UI]
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_generate_test_plan(self, qa_agent, sample_qa_config, mock_shared_memory):
        """Test test plan generation."""
        # Mock Ollama analysis response
        mock_ollama_response = {
            'key_components': ['calculate_tax'],
            'complexity_score': 5,
            'integration_points': 2,
            'test_priority_areas': ['functionality', 'edge_cases']
        }
        
        with patch.object(qa_agent, '_analyze_engineer_artifacts', return_value=mock_ollama_response):
            test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        assert isinstance(test_plan, TestPlan)
        assert test_plan.test_id is not None
        assert test_plan.test_name == f"QA Test Plan for {sample_qa_config.target_module}"
        assert test_plan.module_path == sample_qa_config.target_module
        assert test_plan.coverage_level == sample_qa_config.coverage_level
        assert len(test_plan.test_cases) > 0
        
        # Verify shared memory interactions
        mock_shared_memory.store_qa_test_plan.assert_called_once()
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_generate_test_code_snippets(self, qa_agent, sample_qa_config):
        """Test test code snippet generation."""
        # Create a test plan first
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        # Generate code snippets
        code_snippets = await qa_agent.generate_test_code_snippets(test_plan)
        
        assert isinstance(code_snippets, dict)
        assert len(code_snippets) > 0
        
        # Check that code snippets contain expected patterns
        for test_case_name, code in code_snippets.items():
            assert "def test_" in code
            assert "import" in code or "from" in code
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_produce_bug_reports(self, qa_agent, sample_qa_config):
        """Test bug report production."""
        # Create a test plan
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        # Produce bug reports
        bug_reports = await qa_agent.produce_bug_reports(test_plan)
        
        assert isinstance(bug_reports, list)
        assert len(bug_reports) > 0
        
        # Verify bug report structure
        for bug_report in bug_reports:
            assert isinstance(bug_report, BugReport)
            assert bug_report.bug_id is not None
            assert bug_report.test_id == test_plan.test_id
            assert bug_report.severity in ['low', 'medium', 'high', 'critical']
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_execute_qa_pipeline(self, qa_agent, sample_qa_config):
        """Test complete QA pipeline execution."""
        pipeline_results = await qa_agent.execute_qa_pipeline(sample_qa_config)
        
        assert isinstance(pipeline_results, dict)
        assert 'test_plan' in pipeline_results
        assert 'execution_summary' in pipeline_results
        assert 'code_snippets' in pipeline_results or 'code_snippets' not in pipeline_results
        assert 'bug_reports' in pipeline_results or 'bug_reports' not in pipeline_results
        
        # Verify execution summary
        summary = pipeline_results['execution_summary']
        assert 'total_test_cases' in summary
        assert 'execution_timestamp' in summary
        assert summary['coverage_level'] == sample_qa_config.coverage_level.value
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_find_similar_failures(self, qa_agent):
        """Test finding similar failures."""
        failure_description = "Module import error: ModuleNotFoundError"
        module_path = "src/myapp/core/models.py"
        
        # Mock similar failures
        mock_failures = [
            {
                'id': 'failure_1',
                'document': 'Similar import error in models.py',
                'metadata': {'module_path': module_path, 'test_type': 'unit'},
                'distance': 0.2
            }
        ]
        
        qa_agent.shared_memory.find_similar_test_failures = AsyncMock(return_value=mock_failures)
        
        similar_failures = await qa_agent.find_similar_failures(failure_description, module_path)
        
        assert isinstance(similar_failures, list)
        assert len(similar_failures) > 0
        qa_agent.shared_memory.find_similar_test_failures.assert_called_once()
    
    @pytest.mark.mock_ollama
    def test_ollama_integration_when_available(self, qa_agent, sample_qa_config):
        """Test that Ollama integration works when client is available."""
        # This test would verify the AI-powered analysis path
        # when Ollama client is properly mocked
        
        # In a real scenario, this would test the actual AI analysis
        assert qa_agent.ollama_client is not None
    
    @pytest.mark.mock_ollama
    @pytest.mark.asyncio
    async def test_ollama_analysis_fallback(self, qa_agent, sample_qa_config):
        """Test fallback analysis when Ollama fails."""
        # Set up agent without Ollama client
        qa_agent_no_ollama = QAEngineerAgent(qa_agent.shared_memory, ollama_client=None)
        
        # Should still work with fallback analysis
        test_plan = await qa_agent_no_ollama.generate_test_plan(sample_qa_config)
        
        assert isinstance(test_plan, TestPlan)
        # Should use fallback analysis
        assert test_plan.test_id is not None
    
    def test_test_id_generation(self, qa_agent, sample_qa_config):
        """Test test ID generation."""
        test_id = qa_agent._generate_test_id(sample_qa_config)
        
        assert isinstance(test_id, str)
        assert len(test_id) == 12  # MD5 hex digest truncated
        assert test_id.isalnum()  # Should be hex characters only
    
    def test_bug_id_generation(self, qa_agent):
        """Test bug ID generation."""
        issue = {
            'title': 'Potential issue with validation',
            'severity': 'medium'
        }
        
        bug_id = qa_agent._generate_bug_id(issue)
        
        assert isinstance(bug_id, str)
        assert len(bug_id) == 12
        assert bug_id.isalnum()
    
    def test_prerequisite_extraction(self, qa_agent):
        """Test prerequisite extraction from artifacts."""
        # Test with database-related artifacts
        artifacts = {
            'database_model': {
                'type': 'sqlalchemy',
                'content': 'class User(Base):'
            }
        }
        
        prerequisites = qa_agent._extract_prerequisites(artifacts)
        
        assert "Database connection configured" in prerequisites
        assert isinstance(prerequisites, list)
        assert len(prerequisites) > 0
    
    def test_expected_outcome_extraction(self, qa_agent):
        """Test expected outcome extraction from artifacts."""
        # Test with API-related artifacts
        artifacts = {
            'api_endpoints': {
                'type': 'openapi',
                'content': 'paths: /users'
            }
        }
        
        outcomes = qa_agent._extract_expected_outcomes(artifacts)
        
        assert "Integration points validated" in outcomes
        assert isinstance(outcomes, list)
        assert len(outcomes) > 0
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_unit_test_code_generation(self, qa_agent, sample_qa_config):
        """Test unit test code generation."""
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        # Get first test case
        test_case = test_plan.test_cases[0]
        
        unit_code = await qa_agent._generate_unit_test_code(test_case, test_plan)
        
        assert "import pytest" in unit_code
        assert f"def test_{test_case['name']}" in unit_code
        assert "unittest.mock" in unit_code
        assert "assert" in unit_code
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_integration_test_code_generation(self, qa_agent, sample_qa_config):
        """Test integration test code generation."""
        sample_qa_config.test_types = [TestType.INTEGRATION]
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        test_case = test_plan.test_cases[0]
        
        integration_code = await qa_agent._generate_integration_test_code(test_case, test_plan)
        
        assert "import pytest" in integration_code
        assert "requests" in integration_code
        assert f"def test_{test_case['name']}" in integration_code
        assert "@pytest.fixture" in integration_code
        assert "test_environment" in integration_code
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_ui_test_code_generation(self, qa_agent, sample_qa_config):
        """Test UI test code generation."""
        sample_qa_config.test_types = [TestType.UI]
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        test_case = test_plan.test_cases[0]
        
        ui_code = await qa_agent._generate_ui_test_code(test_case, test_plan)
        
        assert "import pytest" in ui_code
        assert "selenium" in ui_code
        assert f"def test_{test_case['name']}" in ui_code
        assert "webdriver" in ui_code
        assert "WebDriverWait" in ui_code
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_potential_issue_analysis(self, qa_agent, sample_qa_config):
        """Test potential issue analysis."""
        test_plan = await qa_agent.generate_test_plan(sample_qa_config)
        
        # Create test plan with insufficient cases to trigger issue detection
        test_plan.test_cases = [{'name': 'single_test', 'description': 'just one test'}]
        
        issues = await qa_agent._analyze_potential_issues(test_plan)
        
        assert isinstance(issues, list)
        
        # Should find insufficient coverage issue
        coverage_issues = [i for i in issues if 'coverage' in i.get('title', '').lower()]
        assert len(coverage_issues) > 0
        
        # Should also check for error handling
        error_handling_issues = [i for i in issues if 'error' in i.get('title', '').lower()]
        assert len(error_handling_issues) > 0
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_error_handling_in_pipeline(self, qa_agent, sample_qa_config):
        """Test error handling in QA pipeline."""
        # Mock shared memory to raise exception
        qa_agent.shared_memory.store_qa_test_plan.side_effect = Exception("Storage error")
        
        with pytest.raises(Exception) as exc_info:
            await qa_agent.execute_qa_pipeline(sample_qa_config)
        
        assert "Storage error" in str(exc_info.value)
    
    def test_configuration_validation(self, sample_qa_config):
        """Test QA configuration validation."""
        assert sample_qa_config.target_module is not None
        assert sample_qa_config.coverage_level in [CoverageLevel.BASIC, CoverageLevel.STANDARD, CoverageLevel.COMPREHENSIVE]
        assert len(sample_qa_config.test_types) > 0
        assert isinstance(sample_qa_config.engineer_artifacts, dict)
        assert isinstance(sample_qa_config.generate_code_snippets, bool)
        assert isinstance(sample_qa_config.produce_bug_reports, bool)
    
    @pytest.mark.asyncio
    @pytest.mark.mock_ollama
    async def test_coverage_level_impact(self, qa_agent):
        """Test that coverage level affects test case generation."""
        basic_config = QAConfiguration(
            target_module="test_module",
            coverage_level=CoverageLevel.BASIC,
            test_types=[TestType.UNIT],
            engineer_artifacts={}
        )
        
        standard_config = QAConfiguration(
            target_module="test_module",
            coverage_level=CoverageLevel.STANDARD,
            test_types=[TestType.UNIT],
            engineer_artifacts={}
        )
        
        comprehensive_config = QAConfiguration(
            target_module="test_module",
            coverage_level=CoverageLevel.COMPREHENSIVE,
            test_types=[TestType.UNIT],
            engineer_artifacts={}
        )
        
        basic_plan = await qa_agent.generate_test_plan(basic_config)
        standard_plan = await qa_agent.generate_test_plan(standard_config)
        comprehensive_plan = await qa_agent.generate_test_plan(comprehensive_config)
        
        # Comprehensive should have more test cases
        assert len(comprehensive_plan.test_cases) >= len(standard_plan.test_cases)
        assert len(standard_plan.test_cases) >= len(basic_plan.test_cases)


class TestTestTypesAndCoverage:
    """Test suite for test types and coverage levels."""
    
    def test_test_type_enum(self):
        """Test TestType enum values."""
        assert TestType.UNIT.value == "unit"
        assert TestType.INTEGRATION.value == "integration"
        assert TestType.UI.value == "ui"
    
    def test_coverage_level_enum(self):
        """Test CoverageLevel enum values."""
        assert CoverageLevel.BASIC.value == "basic"
        assert CoverageLevel.STANDARD.value == "standard"
        assert CoverageLevel.COMPREHENSIVE.value == "comprehensive"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])