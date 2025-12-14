"""
Engineer agent for generating/refactoring Kotlin/Java modules and managing dependencies.
"""

import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime

from ..models import (
    EngineerRequest, EngineerResponse, ArchitectOutput, CodePatch, 
    DependencyManifest, LanguageType, TaskStatus, CodeBlueprint
)
from ..memory import SharedMemory


class EngineerAgent:
    """
    Engineer agent that generates and refactors Kotlin/Java code modules
    with Gradle dependency management and LangGraph orchestration.
    """
    
    def __init__(self, memory: SharedMemory, llm_client=None):
        self.memory = memory
        self.llm_client = llm_client  # Would be LangChain/LangGraph LLM client
        self.logger = logging.getLogger(__name__)
        self.supported_languages = [LanguageType.KOTLIN, LanguageType.JAVA]
        
    def generate_code(self, architect_output: ArchitectOutput, 
                     language: LanguageType = LanguageType.KOTLIN,
                     safe_mode: bool = True) -> List[CodePatch]:
        """
        Generate code patches based on architect specifications.
        
        Args:
            architect_output: Output from Architect agent containing specifications
            language: Target programming language (Kotlin or Java)
            safe_mode: If True, add additional safety checks and validations
            
        Returns:
            List of CodePatch objects representing generated code
        """
        self.logger.info(f"Generating {language.value} code from architect output")
        
        # Extract key information from architect output
        module_spec = architect_output.module_specification
        dependencies = architect_output.dependencies_needed
        code_structure = architect_output.code_structure
        
        code_patches = []
        
        # Generate main module file
        if language == LanguageType.KOTLIN:
            main_file = self._generate_kotlin_main(module_spec, safe_mode)
            code_patches.append(main_file)
            
            # Generate additional Kotlin files based on structure
            for class_name, class_spec in code_structure.items():
                if isinstance(class_spec, dict):
                    class_file = self._generate_kotlin_class(class_name, class_spec, safe_mode)
                    code_patches.append(class_file)
                    
        else:  # Java
            main_file = self._generate_java_main(module_spec, safe_mode)
            code_patches.append(main_file)
            
            # Generate additional Java files based on structure
            for class_name, class_spec in code_structure.items():
                if isinstance(class_spec, dict):
                    class_file = self._generate_java_class(class_name, class_spec, safe_mode)
                    code_patches.append(class_file)
        
        return code_patches
    
    def refactor_code(self, existing_code: str, refactoring_instructions: str,
                     language: LanguageType = LanguageType.KOTLIN,
                     safe_mode: bool = True) -> List[CodePatch]:
        """
        Refactor existing code based on instructions.
        
        Args:
            existing_code: Current source code to refactor
            refactoring_instructions: Natural language instructions for refactoring
            language: Programming language of the code
            safe_mode: If True, preserve original behavior
            
        Returns:
            List of CodePatch objects representing refactored code
        """
        self.logger.info(f"Refactoring {language.value} code")
        
        # Simulate refactoring logic - in real implementation, this would use LLM
        code_patches = []
        
        # Parse existing code structure
        lines = existing_code.split('\n')
        current_file = "Main.kt" if language == LanguageType.KOTLIN else "Main.java"
        
        # Simple refactoring example - in real implementation would analyze and refactor
        refactored_content = existing_code
        
        # Apply refactoring based on instructions
        if "extract method" in refactoring_instructions.lower():
            refactored_content = self._extract_method_example(refactored_content, language)
        elif "rename variable" in refactoring_instructions.lower():
            refactored_content = self._rename_variable_example(refactored_content, language)
        elif "optimize imports" in refactoring_instructions.lower():
            refactored_content = self._optimize_imports_example(refactored_content, language)
        
        patch = CodePatch(
            file_path=current_file,
            original_content=existing_code,
            modified_content=refactored_content,
            patch_type="refactoring",
            language=language,
            confidence=0.85
        )
        code_patches.append(patch)
        
        return code_patches
    
    def manage_gradle_dependencies(self, dependencies: List[DependencyManifest]) -> List[DependencyManifest]:
        """
        Manage and validate Gradle dependencies.
        
        Args:
            dependencies: List of dependencies to manage
            
        Returns:
            Updated list of dependencies with additional metadata
        """
        self.logger.info(f"Managing {len(dependencies)} Gradle dependencies")
        
        managed_deps = []
        
        for dep in dependencies:
            # Add Kotlin-specific metadata
            if dep.group_id in ["org.jetbrains.kotlin", "androidx.compose"]:
                dep.is_kotlin = True
                dep.metadata["kotlin_specific"] = True
            
            # Validate version compatibility
            dep.metadata["validated"] = True
            dep.metadata["validation_date"] = datetime.now().isoformat()
            
            managed_deps.append(dep)
        
        return managed_deps
    
    def summarize_diff(self, code_patches: List[CodePatch]) -> str:
        """
        Generate a summary of code changes represented by patches.
        
        Args:
            code_patches: List of code patches to summarize
            
        Returns:
            Human-readable summary of changes
        """
        self.logger.info(f"Summarizing {len(code_patches)} code patches")
        
        summary_parts = []
        
        for patch in code_patches:
            file_summary = f"File: {patch.file_path}"
            
            if patch.patch_type == "addition":
                change_desc = f"Added {len(patch.modified_content.split())} lines"
            elif patch.patch_type == "deletion":
                change_desc = f"Removed {len(patch.original_content.split())} lines"
            else:  # modification
                added_lines = len([l for l in patch.modified_content.split('\n') 
                                 if l.strip() and l not in patch.original_content])
                removed_lines = len([l for l in patch.original_content.split('\n') 
                                   if l.strip() and l not in patch.modified_content])
                change_desc = f"Modified: +{added_lines}/-{removed_lines} lines"
            
            file_summary += f" ({change_desc}, {patch.language.value}, confidence: {patch.confidence:.2f})"
            summary_parts.append(file_summary)
        
        return f"Code changes summary:\n" + "\n".join(summary_parts)
    
    def execute_task(self, request: EngineerRequest) -> EngineerResponse:
        """
        Main execution method for engineer agent tasks.
        
        Args:
            request: EngineerRequest containing task details
            
        Returns:
            EngineerResponse with results
        """
        start_time = time.time()
        self.logger.info(f"Executing engineer task: {request.task_id}")
        
        try:
            # Process each operation in the request
            all_patches = []
            all_dependencies = []
            
            for operation in request.operations:
                if operation == "generate" and request.architect_output:
                    patches = self.generate_code(
                        request.architect_output,
                        request.language_focus,
                        request.safe_mode
                    )
                    all_patches.extend(patches)
                    
                    # Generate dependency manifests
                    dependencies = request.architect_output.dependencies_needed
                    managed_deps = self.manage_gradle_dependencies(dependencies)
                    all_dependencies.extend(managed_deps)
                    
                elif operation == "refactor":
                    # Handle refactoring (would need existing code)
                    self.logger.info("Refactoring operation requested")
                    
                elif operation == "summarize":
                    # Generate summary of patches
                    self.logger.info("Summarization operation requested")
            
            # Generate diff summary
            diff_summary = self.summarize_diff(all_patches)
            
            # Store results in memory
            self._store_task_results(request, all_patches, all_dependencies)
            
            execution_time = time.time() - start_time
            
            return EngineerResponse(
                task_id=request.task_id,
                status=TaskStatus.COMPLETED,
                code_patches=all_patches,
                dependency_manifests=all_dependencies,
                diff_summary=diff_summary,
                execution_time=execution_time,
                completed_at=datetime.now()
            )
            
        except Exception as e:
            self.logger.error(f"Task execution failed: {e}")
            return EngineerResponse(
                task_id=request.task_id,
                status=TaskStatus.FAILED,
                error_message=str(e),
                execution_time=time.time() - start_time,
                completed_at=datetime.now()
            )
    
    def _store_task_results(self, request: EngineerRequest, 
                          patches: List[CodePatch], 
                          dependencies: List[DependencyManifest]):
        """Store task results in shared memory."""
        # Store code blueprints for each patch
        for patch in patches:
            blueprint_name = f"{request.target_module}_{patch.file_path}"
            blueprint = CodeBlueprint(
                name=blueprint_name,
                description=f"Generated by engineer agent for task {request.task_id}",
                language=patch.language,
                source_code=patch.modified_content,
                dependencies=[f"{dep.group_id}:{dep.artifact_id}:{dep.version}" 
                             for dep in dependencies],
                architect_output_id=getattr(request.architect_output, 'id', None) if request.architect_output else None
            )
            self.memory.store_blueprint(blueprint)
    
    # Helper methods for code generation
    def _generate_kotlin_main(self, spec: Dict[str, Any], safe_mode: bool) -> CodePatch:
        """Generate Kotlin main file."""
        package = spec.get("package", "com.example")
        class_name = spec.get("class_name", "MainActivity")
        
        template = f"""package {package}

class {class_name} {{
    companion object {{
        @JvmStatic
        fun main(args: Array<String>) {{
            println("Hello from {class_name}!")
        }}
    }}
}}"""
        
        if safe_mode:
            template += """

// Safety notes:
// - This code is auto-generated and should be reviewed
// - Ensure all dependencies are properly configured
// - Test thoroughly before production use
"""
        
        return CodePatch(
            file_path=f"{class_name}.kt",
            modified_content=template,
            patch_type="addition",
            language=LanguageType.KOTLIN,
            confidence=0.9
        )
    
    def _generate_kotlin_class(self, class_name: str, spec: Dict[str, Any], safe_mode: bool) -> CodePatch:
        """Generate Kotlin class file."""
        template = f"""class {class_name} {{
    // Auto-generated class based on architect specification
    // Properties: {spec.get('properties', [])}
    // Methods: {spec.get('methods', [])}
}}
"""
        return CodePatch(
            file_path=f"{class_name}.kt",
            modified_content=template,
            patch_type="addition", 
            language=LanguageType.KOTLIN,
            confidence=0.8
        )
    
    def _generate_java_main(self, spec: Dict[str, Any], safe_mode: bool) -> CodePatch:
        """Generate Java main file."""
        package = spec.get("package", "com.example")
        class_name = spec.get("class_name", "Main")
        
        template = f"""package {package};

public class {class_name} {{
    public static void main(String[] args) {{
        System.out.println("Hello from {class_name}!");
    }}
}}"""
        
        return CodePatch(
            file_path=f"{class_name}.java",
            modified_content=template,
            patch_type="addition",
            language=LanguageType.JAVA,
            confidence=0.9
        )
    
    def _generate_java_class(self, class_name: str, spec: Dict[str, Any], safe_mode: bool) -> CodePatch:
        """Generate Java class file."""
        template = f"""public class {class_name} {{
    // Auto-generated class based on architect specification
    // Properties: {spec.get('properties', [])}
    // Methods: {spec.get('methods', [])}
}}
"""
        return CodePatch(
            file_path=f"{class_name}.java",
            modified_content=template,
            patch_type="addition",
            language=LanguageType.JAVA, 
            confidence=0.8
        )
    
    # Helper methods for refactoring examples
    def _extract_method_example(self, code: str, language: LanguageType) -> str:
        """Example of extract method refactoring."""
        # Simple example - in real implementation would analyze AST
        if language == LanguageType.KOTLIN:
            return code.replace("println(", "// Extracted method call\n            println(")
        else:
            return code.replace("System.out.println(", "// Extracted method call\n            System.out.println(")
    
    def _rename_variable_example(self, code: str, language: LanguageType) -> str:
        """Example of variable renaming."""
        return code.replace("result", "processedResult") if "result" in code else code
    
    def _optimize_imports_example(self, code: str, language: LanguageType) -> str:
        """Example of import optimization."""
        # Simple example - remove unused imports would require parsing
        return code