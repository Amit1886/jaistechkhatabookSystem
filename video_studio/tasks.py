"""
video_studio/tasks.py
Celery / Background tasks for Video Studio rendering.
"""
from __future__ import annotations

import logging
from .render_service import render_project_job

logger = logging.getLogger(__name__)

try:
    from celery import shared_task

    @shared_task(bind=True, name="video_studio.render_video_task")
    def render_video_task(self, job_id: int):
        logger.info("Starting Celery render task for job %s", job_id)
        render_project_job(job_id)
except Exception:
    def render_video_task(job_id: int):
        render_project_job(job_id)
