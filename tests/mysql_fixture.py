"""Each integration test owns a unique schema on the configured MySQL test account."""
import os
from uuid import uuid4

from config import mysql_options
from core.database import LectureRepository, transaction
from core.local_mysql import start_if_configured


def temporary_repository(test):
    start_if_configured()
    options = mysql_options()
    options.update(user=os.environ['MYSQL_TEST_USER'], password=os.environ['MYSQL_TEST_PASSWORD'])
    schema = 'folio_test_' + uuid4().hex
    with transaction(None, options) as cursor:
        cursor.execute(f'CREATE DATABASE `{schema}` CHARACTER SET utf8mb4')

    def cleanup():
        with transaction(None, options) as cursor:
            cursor.execute(f'DROP DATABASE `{schema}`')

    test.addCleanup(cleanup)
    return LectureRepository(schema, options=options)
