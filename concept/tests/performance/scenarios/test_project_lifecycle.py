"""
Scenario: Project Lifecycle

Creates disposable projects, tasks, and comments; exercises their write and
delete endpoints, then removes the project to verify database cascades.
Thresholds: POST/PUT/PATCH/DELETE p95 < 1000 ms.
"""

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class ProjectLifecycleUser(TaskifyBaseUser):
    """Exercises project, task, and comment writes using disposable records."""

    weight = 1

    @staticmethod
    def _check_response(response, expected_status, operation):
        if response.status_code != expected_status:
            response.failure(
                f"{operation}: status {response.status_code}, expected {expected_status}"
            )
            return False
        if response.elapsed.total_seconds() * 1000 > 1000:
            response.failure(
                f"{operation}: response time "
                f"{response.elapsed.total_seconds() * 1000:.0f}ms > 1000ms"
            )
            return False
        return True

    @task
    def create_update_and_delete_project(self):
        """Exercise uncovered write paths and clean up the temporary project."""
        project_id = None
        headers = {"X-User-Id": self.current_user_id}

        try:
            with self.client.post(
                "/api/projects",
                json={"name": "Locust disposable project"},
                name="POST /api/projects",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 201, "create project"):
                    return
                project_id = response.json().get("id")
                if not project_id:
                    response.failure("create project: response did not include an id")
                    return

            with self.client.post(
                f"/api/projects/{project_id}/tasks",
                json={"title": "Locust disposable task"},
                name="POST /api/projects/:projectId/tasks",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 201, "create task"):
                    return
                task_id = response.json().get("id")
                if not task_id:
                    response.failure("create task: response did not include an id")
                    return

            with self.client.put(
                f"/api/tasks/{task_id}",
                json={
                    "title": "Updated Locust disposable task",
                    "description": "Updated by the project lifecycle scenario.",
                },
                name="PUT /api/tasks/:id",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 200, "update task"):
                    return

            with self.client.patch(
                f"/api/tasks/{task_id}/assign",
                json={"assigned_user_id": self.current_user_id},
                name="PATCH /api/tasks/:id/assign",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 200, "assign task"):
                    return

            with self.client.post(
                f"/api/tasks/{task_id}/comments",
                json={"content": "Locust disposable comment"},
                headers=headers,
                name="POST /api/tasks/:taskId/comments",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 201, "create comment"):
                    return
                comment_id = response.json().get("id")
                if not comment_id:
                    response.failure("create comment: response did not include an id")
                    return

            with self.client.put(
                f"/api/comments/{comment_id}",
                json={"content": "Updated Locust disposable comment"},
                headers=headers,
                name="PUT /api/comments/:id",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 200, "update comment"):
                    return

            with self.client.delete(
                f"/api/comments/{comment_id}",
                headers=headers,
                name="DELETE /api/comments/:id",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 200, "delete comment"):
                    return

            with self.client.delete(
                f"/api/tasks/{task_id}",
                name="DELETE /api/tasks/:id",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 200, "delete task"):
                    return

            with self.client.post(
                f"/api/projects/{project_id}/tasks",
                json={"title": "Locust cascade task"},
                name="POST /api/projects/:projectId/tasks",
                catch_response=True,
            ) as response:
                if not self._check_response(response, 201, "create cascade task"):
                    return
                cascade_task_id = response.json().get("id")
                if not cascade_task_id:
                    response.failure("create cascade task: response did not include an id")
                    return

            with self.client.post(
                f"/api/tasks/{cascade_task_id}/comments",
                json={"content": "Removed through project cascade"},
                headers=headers,
                name="POST /api/tasks/:taskId/comments",
                catch_response=True,
            ) as response:
                self._check_response(response, 201, "create cascade comment")
        finally:
            if project_id:
                with self.client.delete(
                    f"/api/projects/{project_id}",
                    name="DELETE /api/projects/:id",
                    catch_response=True,
                ) as response:
                    self._check_response(response, 200, "delete project")
