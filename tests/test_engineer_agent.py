"""
Unit tests for Engineer Agent.
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import tempfile
import shutil

from src.metadevdroid.agents.engineer import EngineerAgent
from src.metadevdroid.memory import SharedMemory
from src.metadevdroid.models import (
    EngineerRequest, ArchitectOutput, DependencyManifest,
    CodePatch, LanguageType, TaskStatus
)


class TestEngineerAgent(unittest.TestCase):
    """Test cases for EngineerAgent."""
    
    def setUp(self):
        """Set up test fixtures."""
        # Create temporary directory for test data
        self.test_dir = tempfile.mkdtemp()
        
        # Create mock memory system
        self.mock_memory = Mock(spec=SharedMemory)
        self.mock_memory.store_blueprint.return_value = True
        
        # Create engineer agent
        self.engineer = EngineerAgent(self.mock_memory, llm_client=Mock())
        
        # Test data
        self.sample_architect_output = ArchitectOutput(
            module_specification={
                "package": "com.example.test",
                "class_name": "TestActivity",
                "language": "kotlin"
            },
            dependencies_needed=[
                DependencyManifest(
                    group_id="androidx.compose",
                    artifact_id="compose-ui",
                    version="1.5.0",
                    is_kotlin=True
                )
            ],
            code_structure={
                "TestViewModel": {
                    "properties": ["data", "status"],
                    "methods": ["loadData", "processData"]
                }
            }
        )
    
    def tearDown(self):
        """Clean up test fixtures."""
        shutil.rmtree(self.test_dir, ignore_errors=True)
    
    def test_agent_initialization(self):
        """Test agent initialization."""
        self.assertIsInstance(self.engineer, EngineerAgent)
        self.assertEqual(self.engineer.memory, self.mock_memory)
        self.assertIn(LanguageType.KOTLIN, self.engineer.supported_languages)
        self.assertIn(LanguageType.JAVA, self.engineer.supported_languages)
    
    def test_generate_kotlin_code(self):
        """Test Kotlin code generation."""
        patches = self.engineer.generate_code(
            self.sample_architect_output,
            language=LanguageType.KOTLIN,
            safe_mode=True
        )
        
        self.assertEqual(len(patches), 2)  # Main file + ViewModel
        
        # Check main file
        main_file = patches[0]
        self.assertIn("TestActivity.kt", main_file.file_path)
        self.assertEqual(main_file.patch_type, "addition")
        self.assertEqual(main_file.language, LanguageType.KOTLIN)
        self.assertGreater(main_file.confidence, 0.0)
        
        # Check ViewModel file
        viewmodel_file = patches[1]
        self.assertIn("TestViewModel.kt", viewmodel_file.file_path)
        self.assertIn("TestViewModel", viewmodel_file.modified_content)
    
    def test_generate_java_code(self):
        """Test Java code generation."""
        patches = self.engineer.generate_code(
            self.sample_architect_output,
            language=LanguageType.JAVA,
            safe_mode=True
        )
        
        self.assertEqual(len(patches), 2)
        
        # Check Java files
        for patch in patches:
            self.assertEqual(patch.language, LanguageType.JAVA)
            if patch.file_path.endswith("TestActivity.java"):
                self.assertIn("package com.example.test;", patch.modified_content)
                self.assertIn("public class TestActivity", patch.modified_content)
    
    def test_manage_gradle_dependencies(self):
        """Test Gradle dependency management."""
        dependencies = self.sample_architect_output.dependencies_needed
        
        managed_deps = self.engineer.manage_gradle_dependencies(dependencies)
        
        self.assertEqual(len(managed_deps), 1)
        dep = managed_deps[0]
        self.assertTrue(dep.is_kotlin)
        self.assertTrue(dep.metadata["validated"])
        self.assertIn("validation_date", dep.metadata)
    
    def test_summarize_diff(self):
        """Test diff summarization."""
        patches = [
            CodePatch(
                file_path="Main.kt",
                original_content="",
                modified_content="class Main { fun main() = println(\"Hello\") }",
                patch_type="addition",
                language=LanguageType.KOTLIN,
                confidence=0.9
            ),
            CodePatch(
                file_path="Helper.kt", 
                original_content="class Helper { fun help() = \"help\" }",
                modified_content="class Helper { fun help() = \"helper\" }",
                patch_type="modification",
                language=LanguageType.KOTLIN,
                confidence=0.8
            )
        ]
        
        summary = self.engineer.summarize_diff(patches)
        
        self.assertIn("Main.kt", summary)
        self.assertIn("Helper.kt", summary)
        self.assertIn("addition", summary)
        self.assertIn("Modified:", summary)
    
    def test_execute_task_success(self):
        """Test successful task execution."""
        request = EngineerRequest(
            operations=["generate"],
            architect_output=self.sample_architect_output,
            language_focus=LanguageType.KOTLIN,
            safe_mode=True
        )
        
        response = self.engineer.execute_task(request)
        
        self.assertEqual(response.status, TaskStatus.COMPLETED)
        self.assertEqual(response.task_id, request.task_id)
        self.assertGreater(len(response.code_patches), 0)
        self.assertGreater(len(response.dependency_manifests), 0)
        self.assertGreater(response.execution_time, 0.0)
        self.assertIn("Code changes summary:", response.diff_summary)
    
    def test_execute_task_empty_operations(self):
        """Test task execution with no operations."""
        request = EngineerRequest(
            operations=[],
            language_focus=LanguageType.KOTLIN
        )
        
        response = self.engineer.execute_task(request)
        
        self.assertEqual(response.status, TaskStatus.COMPLETED)
        self.assertEqual(len(response.code_patches), 0)
        self.assertEqual(len(response.dependency_manifests), 0)
    
    def test_refactor_code(self):
        """Test code refactoring."""
        kotlin_code = '''class Main {
    fun main() {
        println("Hello World")
        val result = calculate()
        println(result)
    }
    
    fun calculate(): Int {
        return 42
    }
}'''
        
        patches = self.engineer.refactor_code(
            kotlin_code,
            "Extract method for printing",
            LanguageType.KOTLIN,
            safe_mode=True
        )
        
        self.assertEqual(len(patches), 1)
        patch = patches[0]
        self.assertEqual(patch.file_path, "Main.kt")
        self.assertEqual(patch.patch_type, "refactoring")
        self.assertIn("Extracted method call", patch.modified_content)
    
    def test_refactor_code_java(self):
        """Test Java code refactoring."""
        java_code = '''public class Main {
    public static void main(String[] args) {
        System.out.println("Hello World");
        int result = calculate();
        System.out.println(result);
    }
    
    public static int calculate() {
        return 42;
    }
}'''
        
        patches = self.engineer.refactor_code(
            java_code,
            "Rename result variable",
            LanguageType.JAVA,
            safe_mode=True
        )
        
        self.assertEqual(len(patches), 1)
        patch = patches[0]
        self.assertEqual(patch.patch_type, "refactoring")
        # The simple refactoring example replaces "result" with "processedResult"
        self.assertIn("processedResult", patch.modified_content)
    
    def test_memory_storage(self):
        """Test that results are stored in memory."""
        request = EngineerRequest(
            task_id="test-123",
            operations=["generate"],
            architect_output=self.sample_architect_output,
            target_module="test_module",
            language_focus=LanguageType.KOTLIN
        )
        
        self.engineer.execute_task(request)
        
        # Verify memory storage calls
        self.assertTrue(self.mock_memory.store_blueprint.called)
        
        # Check that blueprints were stored for each patch
        call_count = self.mock_memory.store_blueprint.call_count
        self.assertGreater(call_count, 0)
        
        # Verify blueprint details in storage calls
        for call in self.mock_memory.store_blueprint.call_args_list:
            args, kwargs = call
            blueprint = args[0]
            self.assertEqual(blueprint.architect_output_id, self.sample_architect_output.module_specification.get("id"))
            self.assertIn("test_module", blueprint.name)
    
    def test_safe_mode_templates(self):
        """Test that safe mode adds additional content."""
        patches_safe = self.engineer.generate_code(
            self.sample_architect_output,
            language=LanguageType.KOTLIN,
            safe_mode=True
        )
        
        patches_unsafe = self.engineer.generate_code(
            self.sample_architect_output,
            language=LanguageType.KOTLIN,
            safe_mode=False
        )
        
        # Safe mode should include additional safety comments
        for patch in patches_safe:
            self.assertIn("Safety notes:", patch.modified_content)
        
        # Unsafe mode should not include safety comments
        for patch in patches_unsafe:
            self.assertNotIn("Safety notes:", patch.modified_content)


class TestCodePatching(unittest.TestCase):
    """Test cases for code patching functionality."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.engineer = EngineerAgent(Mock())
    
    def test_addition_patch(self):
        """Test addition patch creation."""
        patch = CodePatch(
            file_path="NewFile.kt",
            original_content="",
            modified_content="class NewClass",
            patch_type="addition",
            language=LanguageType.KOTLIN,
            confidence=1.0
        )
        
        self.assertEqual(patch.file_path, "NewFile.kt")
        self.assertEqual(patch.patch_type, "addition")
        self.assertEqual(patch.language, LanguageType.KOTLIN)
    
    def test_modification_patch(self):
        """Test modification patch creation."""
        patch = CodePatch(
            file_path="ExistingFile.kt",
            original_content="class OldClass",
            modified_content="class NewClass",
            patch_type="modification",
            language=LanguageType.KOTLIN,
            confidence=0.8
        )
        
        self.assertEqual(patch.file_path, "ExistingFile.kt")
        self.assertEqual(patch.patch_type, "modification")
        self.assertEqual(patch.language, LanguageType.KOTLIN)
    
    def test_deletion_patch(self):
        """Test deletion patch creation."""
        patch = CodePatch(
            file_path="DeleteFile.kt",
            original_content="class ToDelete",
            modified_content="",
            patch_type="deletion",
            language=LanguageType.KOTLIN,
            confidence=0.7
        )
        
        self.assertEqual(patch.file_path, "DeleteFile.kt")
        self.assertEqual(patch.patch_type, "deletion")
        self.assertEqual(patch.language, LanguageType.KOTLIN)


if __name__ == '__main__':
    unittest.main()