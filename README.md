# Course Service

Microservice de gestion des cours du système académique (FastAPI, SQLAlchemy,
PostgreSQL, Kafka). Il possède sa propre base `course_db` : aucun autre service
n'y accède directement.

## Fonctionnalités

| UC | Endpoint | Rôles |
|----|----------|-------|
| UC1 | `POST /api/v1/courses` | ADMIN |
| UC2 | `GET /api/v1/courses` (filtres : code, level, teacher_id, status ; pagination) | authentifiés |
| UC3 | `GET /api/v1/courses/{id}` | authentifiés |
| UC4 | `PATCH /api/v1/courses/{id}` | ADMIN |
| UC5 | `PUT /api/v1/courses/{id}/teacher` | ADMIN |
| UC6 | `GET /api/v1/courses/{id}/performance` | ADMIN, TEACHER (son cours), STUDENT (ses données) |
| UC7 | `GET /api/v1/courses/{id}/summary` | SERVICE |
| NF7 | `GET /health` | public |

Documentation interactive : http://localhost:8000/docs

## Architecture

Couches : API (routers, schémas Pydantic) → services métier → repositories
(interfaces + implémentations SQLAlchemy) → intégrations (client enseignants,
consommateur Kafka).

```
app/
  api/v1/        routes et dépendances
  core/          configuration, sécurité JWT, exceptions, gestionnaires d'erreurs
  schemas/       contrats d'entrée/sortie
  services/      logique métier (UC1 à UC7)
  repositories/  interfaces + implémentations
  models/        modèles ORM
  integrations/  client enseignants (httpx), consommateur Kafka
  database/      moteur et session
migrations/      migrations Alembic
tests/           unit, integration, contract
scripts/         send_event.py (producteur de test)
```

## Prérequis

- Python 3.12 ou plus
- Docker Desktop (pour PostgreSQL et Kafka)

## Lancement local (SQLite)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env      # puis adaptez JWT_SECRET
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Générer un secret JWT :

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

## Lancement avec Docker (PostgreSQL + Kafka + service)

```powershell
docker compose up -d --build
docker exec course-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 --create --topic grading.events --partitions 3 --replication-factor 1
```

Les migrations sont appliquées automatiquement au démarrage du conteneur.
`docker compose down` arrête tout ; `docker compose down -v` efface aussi la base.

## Configuration (`.env`)

| Variable | Rôle | Défaut |
|----------|------|--------|
| `DATABASE_URL` | Base de données | `sqlite:///./course_db.sqlite3` |
| `JWT_SECRET` | Secret de signature (32 octets minimum) | à définir |
| `JWT_ALGORITHM` | Algorithme JWT | `HS256` |
| `TEACHER_SERVICE_URL` | Référentiel des enseignants | `http://localhost:8001` |
| `TEACHER_SERVICE_TIMEOUT` | Timeout en secondes | `3.0` |
| `KAFKA_ENABLED` | Active le consommateur | `false` |
| `KAFKA_BOOTSTRAP_SERVERS` | Broker Kafka | `localhost:9092` |
| `KAFKA_TOPIC` | Topic des événements | `grading.events` |
| `KAFKA_GROUP_ID` | Groupe de consommateurs | `course-service` |

## Authentification

Le service **vérifie** des jetons JWT (émis par l'Auth Service) :
`Authorization: Bearer <token>`, avec les claims `sub`, `role`
(`ADMIN`, `TEACHER`, `STUDENT`, `SERVICE`) et `exp`.
Pour le sub : `student_id` pour un étudiant, `teacher_id` pour un enseignant.

Jeton de test :

```powershell
python -c "import jwt,datetime as d; from app.core.config import settings; print(jwt.encode({'sub':'admin-1','role':'ADMIN','exp':d.datetime.now(d.timezone.utc)+d.timedelta(hours=8)}, settings.jwt_secret, algorithm=settings.jwt_algorithm))"
```

## Format d'erreur uniforme

```json
{"error_code": "COURSE_CODE_ALREADY_EXISTS", "message": "...", "details": null}
```

Codes principaux : 400 `INVALID_TEACHER`, 401 `UNAUTHORIZED`, 403 `FORBIDDEN`,
404 `COURSE_NOT_FOUND`, 409 `COURSE_CODE_ALREADY_EXISTS`, 422 `VALIDATION_ERROR`,
503 `TEACHER_SERVICE_UNAVAILABLE`.

## Événements Kafka (UC6)

Topic `grading.events`, message JSON :

```json
{
  "event_type": "grade.recorded",
  "course_id": "<uuid>",
  "student_id": "stu-1",
  "score_indicator": 15.5,
  "status_label": "EN_COURS",
  "occurred_at": "2026-11-28T16:30:00Z"
}
```

`event_type` : `grade.recorded` ou `performance.updated`. Score entre 0 et 20.
Traitement idempotent : un événement plus ancien que `last_synced_at` est ignoré.
Livraison *at-least-once* (offset validé après traitement).

Envoi manuel :

```powershell
python scripts/send_event.py <UUID_DU_COURS> stu-1 15.5
```

## Tests

```powershell
python -m pytest -v
```

115 tests : unitaires, intégration (API, repositories, migrations) et contrat
(forme des réponses, codes HTTP, OpenAPI).

## Migrations

```powershell
alembic revision --autogenerate -m "description"
alembic upgrade head
```

## Hors périmètre

Authentification, profils étudiants, inscriptions, notes détaillées,
notifications, emplois du temps : services dédiés (voir le document d'analyse).