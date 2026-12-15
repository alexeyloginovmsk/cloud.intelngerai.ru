from alembic import context
from flask import current_app
target_metadata = current_app.extensions["migrate"].db.metadata
def run():
    engine = current_app.extensions["migrate"].db.engine
    if context.is_offline_mode():
        context.configure(url=engine.url.render_as_string(hide_password=False), target_metadata=target_metadata, literal_binds=True)
        with context.begin_transaction():
            context.run_migrations()
    else:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=engine.dialect.name=="sqlite")
            with context.begin_transaction():
                context.run_migrations()
run()
