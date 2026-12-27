"""
Scenario: Mutating API Flows

Creates isolated project, task, and comment resources, exercises update and
delete operations, and cleans them up. Thresholds: POST/PUT/PATCH/DELETE
p95 < 1000 ms.
"""

import uuid

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class MutatingApiFlowsUser(TaskifyBaseUser):
    """User that creates, updates, deletes, and cleans up API resources."""

    weight = 2

    @task
    def mutating_resource_flow(self):
        """Exercise project, task, comment, assignment, and deletion endpoints."""
        run_id = uuid.uuid4().hex
        project_id = None
        task_id = None
        comment_id = None

        with self.client.post(
            "/api/projects",
            json={
                "name": f"Locust mutation {run_id}",
                "description": "Isolated load-test project",
            },
            name="POST /api/projects",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create project: status {resp.status_code}")
                return
            if resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"create project: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
                return
            project_id = resp.json().get("id")

        if not project_id:
            return

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={
                "title": f"Locust task {run_id}",
                "description": "Isolated load-test task",
            },
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create task: status {resp.status_code}")
                self._delete_project(project_id)
                return
            if resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"create task: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
            task_id = resp.json().get("id")

        if not task_id:
            self._delete_project(project_id)
            return

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={
                "title": f"Locust task updated {run_id}",
                "description": "Updated load-test task",
            },
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"update task: status {resp.status_code}")
            elif resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"update task: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": self.current_user_id},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"assign task: status {resp.status_code}")
            elif resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"assign task: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": f"Locust comment {run_id}"},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as resp:
            if resp.status_code != 201:
                resp.failure(f"create comment: status {resp.status_code}")
            else:
                if resp.elapsed.total_seconds() * 1000 > 1000:
                    resp.failure(
                        f"create comment: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                    )
                comment_id = resp.json().get("id")

        if comment_id:
            with self.client.put(
                f"/api/comments/{comment_id}",
                json={"content": f"Locust comment updated {run_id}"},
                headers={"X-User-Id": self.current_user_id},
                name="PUT /api/comments/:id",
                catch_response=True,
            ) as resp:
                if resp.status_code != 200:
                    resp.failure(f"update comment: status {resp.status_code}")
                elif resp.elapsed.total_seconds() * 1000 > 1000:
                    resp.failure(
                        f"update comment: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                    )

            with self.client.delete(
                f"/api/comments/{comment_id}",
                headers={"X-User-Id": self.current_user_id},
                name="DELETE /api/comments/:id",
                catch_response=True,
            ) as resp:
                if resp.status_code != 200:
                    resp.failure(f"delete comment: status {resp.status_code}")
                elif resp.elapsed.total_seconds() * 1000 > 1000:
                    resp.failure(
                        f"delete comment: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                    )

        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"delete task: status {resp.status_code}")
            elif resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"delete task: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )

        self._delete_project(project_id)

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as resp:
            if resp.status_code != 200:
                resp.failure(f"delete project: status {resp.status_code}")
            elif resp.elapsed.total_seconds() * 1000 > 1000:
                resp.failure(
                    f"delete project: response time {resp.elapsed.total_seconds()*1000:.0f}ms > 1000ms"
                )
