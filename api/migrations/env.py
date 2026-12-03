import logging
from logging.config import fileConfig

from flask import current_app
from alembic import context


config = context.config

fileConfig(config.config_file_name)
logger = logging.getLogger("alembic.env")


def get_engine():
    try:
        return current_app.extensions["migrate"].db.get_engine()
    except (TypeError, AttributeError):
        return current_app.extensions["migrate"].db.engine


def get_engine_url():
    try:
        return get_engine().url.render_as_string(
            hide_password=False
        ).replace("%", "%%")
    except AttributeError:
        return str(get_engine().url).replace("%", "%%")


config.set_main_option("sqlalchemy.url", get_engine_url())
target_db = current_app.extensions["migrate"].db


def get_metadata():
    if hasattr(target_db, "metadatas"):
        return target_db.metadatas[None]
    return target_db.metadata


def run_migrations_offline():
    """Generate migration SQL without a database connection."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=get_metadata(),
        literal_binds=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_sqlite_migrations(connection, conf_args):
    """Allow SQLite table rebuilds while preserving referential integrity."""

    connection.exec_driver_sql("PRAGMA foreign_keys=OFF")

    try:
        if connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar() != 0:
            raise RuntimeError(
                "Could not suspend SQLite foreign-key enforcement"
            )

        connection.commit()

        # Explicitly begin a transaction so SQLite DDL can be rolled back.
        connection.exec_driver_sql("BEGIN")

        sqlite_args = dict(conf_args)
        sqlite_args["transactional_ddl"] = True

        context.configure(
            connection=connection,
            target_metadata=get_metadata(),
            **sqlite_args,
        )

        with context.begin_transaction():
            context.run_migrations()

        violations = connection.exec_driver_sql(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if violations:
            raise RuntimeError(
                f"Migration produced {len(violations)} "
                "foreign-key violations"
            )

        connection.commit()

    except BaseException:
        connection.rollback()
        raise

    finally:
        connection.rollback()
        connection.exec_driver_sql("PRAGMA foreign_keys=ON")

        if connection.exec_driver_sql(
            "PRAGMA foreign_keys"
        ).scalar() != 1:
            connection.invalidate()
            raise RuntimeError(
                "Could not restore SQLite foreign-key enforcement"
            )

        connection.commit()


def run_migrations_online():
    """Apply migrations using a database connection."""

    def process_revision_directives(context, revision, directives):
        if getattr(config.cmd_opts, "autogenerate", False):
            script = directives[0]

            if script.upgrade_ops.is_empty():
                directives[:] = []
                logger.info("No changes in schema detected.")

    conf_args = dict(
        current_app.extensions["migrate"].configure_args
    )

    if conf_args.get("process_revision_directives") is None:
        conf_args["process_revision_directives"] = (
            process_revision_directives
        )

    with get_engine().connect() as connection:
        if connection.dialect.name == "sqlite":
            run_sqlite_migrations(connection, conf_args)
        else:
            context.configure(
                connection=connection,
                target_metadata=get_metadata(),
                **conf_args,
            )

            with context.begin_transaction():
                context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
