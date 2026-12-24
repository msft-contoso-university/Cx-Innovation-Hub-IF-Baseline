"""
Scenario: Comment Mutations

Creates a comment, updates it as its author, and deletes it.
Thresholds: POST/PUT p95 < 1000 ms, DELETE p95 < 1000 ms.
"""

import random
import time

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class CommentMutationUser(TaskifyBaseUser):
    """User that creates and cleans up a comment owned by its session."""

    weight = 2

    def _check_mutation(self, response, name, success_status):
        if response.status_code != success_status:
            response.failure(f"{name}: status {response.status_code}")
            return False
        elapsed_ms = response.elapsed.total_seconds() * 1000
        if elapsed_ms > 1000:
            response.failure(f"{name}: response time {elapsed_ms:.0f}ms > 1000ms")
            return False
        return True

    @task
    def comment_lifecycle(self):
        if not self.projects:
            return

        project = random.choice(self.projects)
        project_id = project["id"]

        with self.client.get(
            f"/api/projects/{project_id}/tasks",
            name="[comment mutations] GET /api/projects/:id/tasks",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(
                    f"comment lifecycle tasks: status {response.status_code}"
                )
                return
            tasks = response.json()

        if not tasks:
            return

        task_id = random.choice(tasks)["id"]
        marker = f"Locust comment {int(time.time() * 1000)}"

        with self.client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": marker},
            headers={"X-User-Id": self.current_user_id},
            name="POST /api/tasks/:taskId/comments",
            catch_response=True,
        ) as response:
            if not self._check_mutation(response, "create comment", 201):
                return
            comment = response.json()

        comment_id = comment["id"]

        with self.client.put(
            f"/api/comments/{comment_id}",
            json={"content": f"{marker} - updated"},
            headers={"X-User-Id": self.current_user_id},
            name="PUT /api/comments/:id",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "update comment", 200)

        with self.client.delete(
            f"/api/comments/{comment_id}",
            headers={"X-User-Id": self.current_user_id},
            name="DELETE /api/comments/:id",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "delete comment", 200)
