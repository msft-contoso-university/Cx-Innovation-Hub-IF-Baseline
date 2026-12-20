"""
Scenario: API Mutations

Creates temporary project and task data, then exercises task and comment
mutations and cleans up all resources it creates.
Thresholds: GET p95 < 500 ms, POST/PUT/PATCH/DELETE p95 < 1000 ms.
"""

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class MutationActivityUser(TaskifyBaseUser):
    """User that exercises mutation endpoints and cleans up temporary data."""

    weight = 2

    @task
    def project_task_comment_lifecycle(self):
        project_id = None
        task_id = None
        comment_id = None

        with self.client.post(
            "/api/projects",
            json={"name": "Locust mutation project", "description": "Temporary performance test project"},
            name="POST /api/projects",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create project: status {resp.status_code}")
                return
            project_id = str(resp.json()["id"])

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={"title": "Locust mutation task", "description": "Temporary performance test task"},
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create task: status {resp.status_code}")
                self._delete_project(project_id)
                return
            task_id = str(resp.json()["id"])

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={"title": "Locust updated task", "description": "Updated by performance test"},
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"update task: status {resp.status_code}")

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"assign task: status {resp.status_code}")

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "Locust mutation comment"},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create comment: status {resp.status_code}")
            else:
                comment_id = str(resp.json()["id"])

        if comment_id:
            with self.client.put(
                f"/api/comments/{comment_id}",
                json={"content": "Locust updated comment"},
                headers={"X-User-Id": self.current_user_id},
                name="PUT /api/comments/:id",
                catch_response=True,
            ) as resp:
                if resp.status_code != 200:
                    resp.failure(f"update comment: status {resp.status_code}")

            with self.client.delete(
                f"/api/comments/{comment_id}",
                headers={"X-User-Id": self.current_user_id},
                name="DELETE /api/comments/:id",
                catch_response=True,
            ) as resp:
                if resp.status_code != 200:
                    resp.failure(f"delete comment: status {resp.status_code}")

        self._delete_task(task_id)
        self._delete_project(project_id)

    def _delete_task(self, task_id):
        if not task_id:
            return
        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"delete task: status {resp.status_code}")

    def _delete_project(self, project_id):
        if not project_id:
            return
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"delete project: status {resp.status_code}")
