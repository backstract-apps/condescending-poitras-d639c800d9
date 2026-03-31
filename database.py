

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

engine = create_engine(
     "sqlite+libsql:///embedded.db",
     connect_args={
         "sync_url": "libsql://coll-fa3803bf27724be6a70a1321802574cd-mayson.aws-ap-south-1.turso.io",
         "auth_token": "eyJhbGciOiJFZERTQSIsInR5cCI6IkpXVCJ9.eyJpYXQiOjE3NzQ5NTM4MjYsInAiOnsicm9hIjp7Im5zIjpbIjAxOWQ0MzdkLWRmMDEtNzczZi1hMmM3LWNmZjBhOGEyM2FjYSJdfSwicnciOnsibnMiOlsiMDE5ZDQzN2QtZGYwMS03NzNmLWEyYzctY2ZmMGE4YTIzYWNhIl19fSwicmlkIjoiNDk2NWZkZTEtOGI5Ni00Njc2LTk4MTItNmJjNmQ0ZTRhNGI1In0.dVBn6w79N8ykK0OBohJrni2GW4oRjh4zgUg4tXx8YIB_PqJklMFIb6hS2TuQ1JQ9JITx2V2zrLcxlasAyjshBQ",
     },
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)
Base = declarative_base()

