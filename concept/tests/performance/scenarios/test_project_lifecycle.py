"""
Scenario: Project Lifecycle

Exercises project and task mutation paths, comment ownership, and cleanup.
Thresholds: GET p95 < 500 ms, POST/PUT/PATCH/DELETE p95 < 1000 ms.
"""

import uuid

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class ProjectLifecycleUser(TaskifyBaseUser):
    """Create, mutate, and clean up an isolated project lifecycle."""

    weight = 2

    def _failed(self, response, operation):
        if response.status_code < 200 or response.status_code >= 300:
            response.failure(f"{operation}: status {response.status_code}")
            return True

        threshold = 500 if operation.startswith("GET ") else 1000
        elapsed_ms = response.elapsed.total_seconds() * 1000
        if elapsed_ms > threshold:
            response.failure(
                f"{operation}: response time {elapsed_ms:.0f}ms > {threshold}ms"
            )
            return True
        return False

    @task
    def project_lifecycle(self):
        """Create a project and task, mutate both, then delete the resources."""
        unique_name = f"Load test project {uuid.uuid4().hex[:12]}"

        with self.client.post(
            "/api/projects",
            json={"name": unique_name, "description": "Deterministic cleanup lifecycle"},
            name="POST /api/projects",
            catch_response=True,
        ) as project_resp:
            if self._failed(project_resp, "POST /api/projects"):
                return
            project = project_resp.json()

        project_id = project.get("id", project.get("_id"))
        if not project_id:
            project_resp.failure("POST /api/projects: missing project id")
            return

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={
                "title": "Load test task",
                "description": "Created by project lifecycle scenario",
                "assigned_user_id": self.current_user_id,
            },
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as task_resp:
            if self._failed(task_resp, "POST /api/projects/:projectId/tasks"):
                self.client.delete(
                    f"/api/projects/{project_id}",
                    name="DELETE /api/projects/:id",
                    catch_response=True,
                )
                return
            task = task_resp.json()

        task_id = task.get("id", task.get("_id"))
        if not task_id:
            task_resp.failure("POST /api/projects/:projectId/tasks: missing task id")
            self.client.delete(
                f"/api/projects/{project_id}",
                name="DELETE /api/projects/:id",
                catch_response=True,
            )
            return

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={"title": "Updated load test task", "description": "Updated title"},
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as update_resp:
            if self._failed(update_resp, "PUT /api/tasks/:id"):
                self._delete_task(task_id)
                self._delete_project(project_id)
                return

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as assign_resp:
            if self._failed(assign_resp, "PATCH /api/tasks/:id/assign"):
                self._delete_task(task_id)
                self._delete_project(project_id)
                return

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "Lifecycle comment"},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as comment_resp:
            if self._failed(comment_resp, "POST /api/tasks/:taskId/comments"):
                self._delete_task(task_id)
                self._delete_project(project_id)
                return
            comment = comment_resp.json()

        comment_id = comment.get("id", comment.get("_id"))
        if comment_id:
            with self.client.put(
                f"/api/comments/{comment_id}",
                json={"content": "Updated lifecycle comment"},
                headers={"X-User-Id": self.current_user_id},
                name="PUT /api/comments/:id",
                catch_response=True,
            ) as edit_resp:
                self._failed(edit_resp, "PUT /api/comments/:id")

            with self.client.delete(
                f"/api/comments/{comment_id}",
                headers={"X-User-Id": self.current_user_id},
                name="DELETE /api/comments/:id",
                catch_response=True,
            ) as delete_comment_resp:
                self._failed(delete_comment_resp, "DELETE /api/comments/:id")

        self._delete_task(task_id)
        self._delete_project(project_id)

    def _delete_task(self, task_id):
        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as response:
            self._failed(response, "DELETE /api/tasks/:id")

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as response:
            self._failed(response, "DELETE /api/projects/:id")
