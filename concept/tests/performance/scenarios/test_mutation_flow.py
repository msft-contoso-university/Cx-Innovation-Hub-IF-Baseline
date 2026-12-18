"""
Scenario: Mutating Project and Task Flow

Simulates project, task, and comment mutations with cleanup.
Thresholds: POST/PUT/PATCH p95 < 1000 ms.
"""

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class MutationFlowUser(TaskifyBaseUser):
    """Creates and cleans up a project, task, and comment."""

    weight = 2

    @task
    def mutation_flow(self):
        """Exercise mutating endpoints and remove created resources."""
        with self.client.post(
            "/api/projects",
            json={
                "name": "Locust mutation coverage",
                "description": "Temporary project created by the load test",
            },
            name="POST /api/projects",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"mutation project create: status {resp.status_code}")
                return
            if resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"mutation project create: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
                return
            project_id = resp.json()["id"]

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={
                "title": "Locust mutation task",
                "description": "Temporary task created by the load test",
                "assigned_user_id": self.current_user_id,
            },
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"mutation task create: status {resp.status_code}")
                self._delete_project(project_id)
                return
            if resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"mutation task create: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
                return
            task_id = resp.json()["id"]

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={
                "title": "Locust mutation task updated",
                "description": "Updated by the load test",
            },
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation task update")

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation task assign")

        with self.client.patch(
            f"/api/tasks/{task_id}/status",
            json={"status": "in_progress", "position": 0},
            name="PATCH /api/tasks/:id/status",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation task status")

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            headers={"X-User-Id": self.current_user_id},
            json={"content": "Locust mutation comment"},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"mutation comment create: status {resp.status_code}")
                self._delete_task(task_id)
                self._delete_project(project_id)
                return
            if resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"mutation comment create: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
                return
            comment_id = resp.json()["id"]

        with self.client.put(
            f"/api/comments/{comment_id}",
            headers={"X-User-Id": self.current_user_id},
            json={"content": "Locust mutation comment updated"},
            name="PUT /api/comments/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation comment update")

        with self.client.delete(
            f"/api/comments/{comment_id}",
            headers={"X-User-Id": self.current_user_id},
            name="DELETE /api/comments/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation comment delete")

        self._delete_task(task_id)
        self._delete_project(project_id)

    def _check_mutation_response(self, resp, label):
        if resp.status_code < 200 or resp.status_code >= 300:
            resp.failure(f"{label}: status {resp.status_code}")
        elif resp.elapsed.total_seconds() * 1000 > 1000:
            resp.failure(
                f"{label}: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
            )

    def _delete_task(self, task_id):
        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation task delete")

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as resp:
            self._check_mutation_response(resp, "mutation project delete")
