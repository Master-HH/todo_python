from .models import TaskEntity, UserEntity


def user_data(user: UserEntity):
    return {
        "username": user.username,
        "recoveryComplete": user.has_recovery_information,
    }


def task_data(task: TaskEntity):
    return {
        "taskId": task.task_id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "createdAt": task.created_at.isoformat().replace("+00:00", "Z"),
    }
