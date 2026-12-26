"""
Scenario: Project CRUD Lifecycle

Creates temporary project, task, and comment resources, exercises mutation
endpoints, and cleans them up. Threshold: POST/PUT/PATCH/DELETE p95 < 1000 ms.
"""

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class ProjectCrudUser(TaskifyBaseUser):
    """Exercises project, task, assignment, and comment mutation endpoints."""

    weight = 1

    def _check_mutation(self, resp, operation):
        if resp.status_code < 200 or resp.status_code >= 300:
            resp.failure(f"{operation}: status {resp.status_code}")
            return False
        elapsed_ms = resp.elapsed.total_seconds() * 1000
        if elapsed_ms > 1000:
            resp.failure(f"{operation}: response time {elapsed_ms:.0f}ms > 1000ms")
            return False
        return True

    @task
    def project_crud_lifecycle(self):
        project_id = None
        task_id = None
        comment_id = None

        with self.client.post(
            "/api/projects",
            json={
                "name": f"Locust CRUD {self.current_user_id}",
                "description": "Temporary performance test project",
            },
            name="POST /api/projects",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create project"):
                return
            project_id = resp.json().get("id")

        if not project_id:
            return

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={
                "title": "Temporary Locust task",
                "description": "Created by project CRUD performance scenario",
                "assigned_user_id": self.current_user_id,
            },
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create task"):
                self._delete_project(project_id)
                return
            task_id = resp.json().get("id")

        if not task_id:
            self._delete_project(project_id)
            return

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={
                "title": "Updated Locust task",
                "description": "Updated by project CRUD performance scenario",
            },
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "update task")

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "assign task")

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "Temporary Locust comment"},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as resp:
            if not self._check_mutation(resp, "create comment"):
                self._delete_task(task_id)
                self._delete_project(project_id)
                return
            comment_id = resp.json().get("id")

        if comment_id:
            with self.client.put(
                f"/api/comments/{comment_id}",
                json={"content": "Updated Locust comment"},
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

        self._delete_task(task_id)
        self._delete_project(project_id)

    def _delete_task(self, task_id):
        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "delete task")

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation(resp, "delete project")
