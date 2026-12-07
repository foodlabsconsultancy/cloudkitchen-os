
from celery import Celery
import os
celery_app = Celery("cloudkitchen", broker=os.getenv("REDIS_URL","redis://localhost:6379"))
