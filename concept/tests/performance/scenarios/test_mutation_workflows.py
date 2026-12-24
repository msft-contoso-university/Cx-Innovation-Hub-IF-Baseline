"""
Scenario: Mutation Workflows

Creates temporary projects and tasks, exercises updates and assignment,
then deletes the temporary resources.
Thresholds: POST/PUT/PATCH p95 < 1000 ms, DELETE p95 < 1000 ms.
"""

import time

from locust import task

try:
    from .base import TaskifyBaseUser
except ImportError:
    from base import TaskifyBaseUser


class MutationWorkflowUser(TaskifyBaseUser):
    """User that creates and cleans up project and task resources."""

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
    def project_task_lifecycle(self):
        unique = f"{self.current_user_id}-{int(time.time() * 1000)}"

        with self.client.post(
            "/api/projects",
            json={
                "name": f"Load Test {unique}",
                "description": "Temporary project created by Locust",
            },
            name="POST /api/projects",
            catch_response=True,
        ) as response:
            if not self._check_mutation(response, "create project", 201):
                return
            project = response.json()

        project_id = project["id"]

        with self.client.post(
            f"/api/projects/{project_id}/tasks",
            json={
                "title": f"Load Test Task {unique}",
                "description": "Temporary task created by Locust",
                "assigned_user_id": self.current_user_id,
            },
            name="POST /api/projects/:projectId/tasks",
            catch_response=True,
        ) as response:
            if not self._check_mutation(response, "create task", 201):
                self._delete_project(project_id)
                return
            task = response.json()

        task_id = task["id"]

        with self.client.put(
            f"/api/tasks/{task_id}",
            json={
                "title": f"Updated Load Test Task {unique}",
                "description": "Temporary task updated by Locust",
            },
            name="PUT /api/tasks/:id",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "update task", 200)

        with self.client.patch(
            f"/api/tasks/{task_id}/assign",
            json={"assigned_user_id": None},
            name="PATCH /api/tasks/:id/assign",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "unassign task", 200)

        with self.client.delete(
            f"/api/tasks/{task_id}",
            name="DELETE /api/tasks/:id",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "delete task", 200)

        self._delete_project(project_id)

    def _delete_project(self, project_id):
        with self.client.delete(
            f"/api/projects/{project_id}",
            name="DELETE /api/projects/:id",
            catch_response=True,
        ) as response:
            self._check_mutation(response, "delete project", 200)
