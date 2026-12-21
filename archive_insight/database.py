import sqlite3
import os

class ArchiveDB:
    def __init__(self, db_path="archives.db"):
        self.db_path = db_path
        self.init_db()

    def get_connection(self):
        return sqlite3.connect(self.db_path)

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            # Tabla para los archivos comprimidos encontrados
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS archives (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_path TEXT UNIQUE,
                    filename TEXT,
                    size INTEGER,
                    modified_date TEXT
                )
            ''')
            # Tabla para el contenido de cada archivo comprimido
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS archive_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    archive_id INTEGER,
                    internal_path TEXT,
                    name TEXT,
                    extension TEXT,
                    size INTEGER,
                    modified_date TEXT,
                    is_directory BOOLEAN,
                    FOREIGN KEY (archive_id) REFERENCES archives (id) ON DELETE CASCADE
                )
            ''')
            conn.commit()

    def register_archive(self, full_path, filename, size, modified_date):
        # Normalizar separadores (/ -> \) para que la misma ruta
        # escrita de distinta forma no duplique el registro
        full_path = os.path.normpath(full_path)
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT id FROM archives WHERE full_path = ? COLLATE NOCASE',
                (full_path,))
            row = cursor.fetchone()
            if row:
                archive_id = row[0]
                cursor.execute('''
                    UPDATE archives SET filename = ?, size = ?, modified_date = ?
                    WHERE id = ?
                ''', (filename, size, modified_date, archive_id))
            else:
                cursor.execute('''
                    INSERT INTO archives (full_path, filename, size, modified_date)
                    VALUES (?, ?, ?, ?)
                ''', (full_path, filename, size, modified_date))
                archive_id = cursor.lastrowid
            return archive_id

    def get_archive(self, full_path):
        full_path = os.path.normpath(full_path)
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT id, size, modified_date FROM archives WHERE full_path = ? COLLATE NOCASE',
                (full_path,))
            return cursor.fetchone()

    def clear_archive_contents(self, archive_id):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('DELETE FROM archive_items WHERE archive_id = ?', (archive_id,))

    def add_archive_item(self, archive_id, internal_path, name, extension, size, modified_date, is_directory):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO archive_items (archive_id, internal_path, name, extension, size, modified_date, is_directory)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (archive_id, internal_path, name, extension, size, modified_date, is_directory))

    def search_items(self, name=None, extension=None, min_size=None, max_size=None, date_from=None, date_to=None, internal_folder=None, limit=None):
        query = '''
            SELECT ai.name, ai.internal_path, ai.extension, ai.size, ai.modified_date, a.full_path
            FROM archive_items ai
            JOIN archives a ON ai.archive_id = a.id
            WHERE 1=1
        '''
        params = []

        if name:
            query += " AND ai.name LIKE ?"
            params.append(f"%{name}%")
        if extension:
            query += " AND ai.extension LIKE ?"
            params.append(f"%{extension}%")
        if min_size is not None:
            query += " AND ai.size >= ?"
            params.append(min_size)
        if max_size is not None:
            query += " AND ai.size <= ?"
            params.append(max_size)
        if date_from:
            query += " AND ai.modified_date >= ?"
            params.append(date_from)
        if date_to:
            query += " AND ai.modified_date <= ?"
            params.append(date_to + ' 23:59:59' if len(date_to) == 10 else date_to)
        if internal_folder:
            query += " AND ai.internal_path LIKE ?"
            params.append(f"%{internal_folder}%")
        if limit is not None:
            query += " LIMIT ?"
            params.append(limit)

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
