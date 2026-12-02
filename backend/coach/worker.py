import os
from redis import Redis
from rq import Worker

if __name__ == '__main__':
    Worker(['ocr'], connection=Redis.from_url(os.environ['REDIS_URL'])).work()
