"""
Scenario: Mutation CRUD Flow

Creates temporary project, task, and comment records, exercises their update
and delete endpoints, and removes the records created by the scenario.
Thresholds: mutation p95 < 1000 ms.
"""

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class MutationCRUDUser(TaskifyBaseUser):
    """User that exercises the mutation API endpoints."""

    weight = 2

    @staticmethod
    def _check_mutation(resp, operation):
        if resp.status_code < 200 or resp.status_code >= 300:
            resp.failure(f"{operation}: status {resp.status_code}")
            return False
        elapsed_ms = resp.elapsed.total_seconds() * 1000
        if elapsed_ms > 1000:
            resp.failure(f"{operation}: response time {elapsed_ms:.0f}ms > 1000ms")
            return False
        return True

    @task
    def mutation_crud_flow(self):
        """Create and clean up records through the mutation endpoints."""
        project_name = f"Locust CRUD {self.current_user_id}"

        with self.client.post(
            "/api/projects",
            json={"name": project_name, "description": "Temporary Locust load-test project"},
            name="POST /api/projects",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create project"):
                return
            project = resp.json()

        project_id = project.get("id", project.get("_id"))
        if not project_id:
            return

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={"title": "Locust CRUD task", "description": "Temporary load-test task"},
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create task"):
                self._delete_project(project_id)
                return
            task = resp.json()

        task_id = task.get("id", task.get("_id"))
        if not task_id:
            self._delete_project(project_id)
            return

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={"title": "Locust CRUD task updated", "description": "Updated load-test task"},
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "update task"):
                self._delete_project(project_id)
                return

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "assign task"):
                self._delete_project(project_id)
                return

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "Temporary Locust CRUD comment"},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create comment"):
                self._delete_project(project_id)
                return
            comment = resp.json()

        comment_id = comment.get("id", comment.get("_id"))
        if not comment_id:
            self._delete_project(project_id)
            return

        with self.client.put(
            f"/api/comments/{comment_id}",
            json={"content": "Updated Locust CRUD comment"},
            headers={"X-User-Id": self.current_user_id},
            name="PUT /api/comments/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "update comment")

        with self.client.delete(
            f"/api/comments/{comment_id}",
            headers={"X-User-Id": self.current_user_id},
            name="DELETE /api/comments/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "delete comment")

        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "delete task")

        self._delete_project(project_id)

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "delete project")
