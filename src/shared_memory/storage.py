import json
from datetime import datetime, timezone
from typing import Optional, Dict, Any
from pathlib import Path


class SharedMemory:
    def __init__(self, storage_path: str = "/tmp/ui_designer_storage"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.ui_artifacts_path = self.storage_path / "ui_artifacts"
        self.ui_artifacts_path.mkdir(exist_ok=True)
        self.tasks_path = self.storage_path / "tasks"
        self.tasks_path.mkdir(exist_ok=True)
        self.idempotency_path = self.storage_path / "idempotency"
        self.idempotency_path.mkdir(exist_ok=True)
    
    def store_ui_artifact(self, task_id: str, artifact: Dict[str, Any]) -> None:
        artifact_file = self.ui_artifacts_path / f"{task_id}.json"
        with open(artifact_file, "w") as f:
            json.dump(artifact, f, indent=2)
    
    def get_ui_artifact(self, task_id: str) -> Optional[Dict[str, Any]]:
        artifact_file = self.ui_artifacts_path / f"{task_id}.json"
        if not artifact_file.exists():
            return None
        with open(artifact_file, "r") as f:
            return json.load(f)
    
    def store_task(self, task_id: str, task_data: Dict[str, Any]) -> None:
        task_file = self.tasks_path / f"{task_id}.json"
        task_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        with open(task_file, "w") as f:
            json.dump(task_data, f, indent=2)
    
    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        task_file = self.tasks_path / f"{task_id}.json"
        if not task_file.exists():
            return None
        with open(task_file, "r") as f:
            return json.load(f)
    
    def store_idempotency_token(self, token: str, task_id: str) -> None:
        token_file = self.idempotency_path / f"{token}.json"
        with open(token_file, "w") as f:
            json.dump({"task_id": task_id, "created_at": datetime.now(timezone.utc).isoformat()}, f)
    
    def get_task_by_idempotency_token(self, token: str) -> Optional[str]:
        token_file = self.idempotency_path / f"{token}.json"
        if not token_file.exists():
            return None
        with open(token_file, "r") as f:
            data = json.load(f)
            return data.get("task_id")
    
    def is_available(self) -> bool:
        try:
            test_file = self.storage_path / ".health_check"
            test_file.touch()
            test_file.unlink()
            return True
        except Exception:
            return False
