from Workers.BaseWorker import BaseWorker
from Utilities.ResolveUserId import resolve_user_id
import logging
import time

logger = logging.getLogger(__name__)


class ListWorker(BaseWorker):
    def __init__(self):
        pass

    PAGE_SIZE = 25

    def get_list(self, user_id, list_id, page):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_cursor_context(dictionary=True) as cursor:
                current_step = "resolve_user_id"
                internal_user_id = resolve_user_id(cursor, user_id)

                current_step = "verify_list_ownership"
                cursor.execute(
                    "SELECT list_name FROM user_lists WHERE list_id = %s AND user_id = %s",
                    (list_id, internal_user_id)
                )
                list_row = cursor.fetchone()
                if not list_row:
                    logger.warning(f"List not found for user: list_id={list_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": True}

                current_step = "fetch_list_items"
                offset = (page - 1) * self.PAGE_SIZE
                cursor.execute(
                    """
                    SELECT v.* FROM items_complete_view v
                    INNER JOIN list_items li ON li.item_id = v.id
                    WHERE li.list_id = %s
                    ORDER BY li.date_added DESC
                    LIMIT %s OFFSET %s
                    """,
                    (list_id, self.PAGE_SIZE + 1, offset)
                )
                rows = cursor.fetchall()

            has_more = len(rows) > self.PAGE_SIZE
            items = [self._row_to_item(row) for row in rows[:self.PAGE_SIZE]]

            logger.info(f"Retrieved list: list_id={list_id} page={page} item_count={len(items)} has_more={has_more} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
            return {
                "passed": True,
                "not_found": False,
                "list_name": list_row['list_name'],
                "items": items,
                "next_page": page + 1 if has_more else None
            }

        except Exception as e:
            logger.error(f"Failed to get list: list_id={list_id} page={page} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "get_list", current_step, user_id=user_id, list_id=list_id, page=page)

    def confirm_list_ownership(self, user_id, list_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_cursor_context(dictionary=True) as cursor:
                # This gets called from outside of ListWorker, so always take in the Clerk user_id and convert
                current_step = "resolve_user_id"
                internal_user_id = resolve_user_id(cursor, user_id)

                current_step = "verify_list_ownership"
                cursor.execute(
                    "SELECT list_id FROM user_lists WHERE list_id = %s AND user_id = %s",
                    (list_id, internal_user_id)
                )
                if not cursor.fetchone():
                    logger.warning(f"List not found for user: list_id={list_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": True}
                return {"passed": True, "not_found": False}

        except Exception as e:
            logger.error(f"Failed to confirm list ownership: step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "confirm_list_ownership", current_step, user_id=user_id, list_id=list_id)

    def get_list_names(self, user_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_cursor_context(dictionary=True) as cursor:
                current_step = "resolve_user_id"
                internal_user_id = resolve_user_id(cursor, user_id)

                current_step = "fetch_list_names"
                cursor.execute(
                    "SELECT list_id, list_name FROM user_lists WHERE user_id = %s ORDER BY date_added",
                    (internal_user_id,)
                )
                rows = cursor.fetchall()

            logger.info(f"Retrieved list names: list_count={len(rows)} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
            return {"passed": True, "lists": rows}

        except Exception as e:
            logger.error(f"Failed to get list names: step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "get_list_names", current_step, user_id=user_id)

    def get_user_lists(self, user_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_cursor_context(dictionary=True) as cursor:
                current_step = "resolve_user_id"
                internal_user_id = resolve_user_id(cursor, user_id)

                current_step = "fetch_lists"
                query = """
                    SELECT * FROM (
                        SELECT
                            ul.list_id,
                            ul.list_name,
                            v.id,
                            v.img_link,
                            ROW_NUMBER() OVER (
                                PARTITION BY ul.list_id ORDER BY li.date_added DESC
                            ) AS rn
                        FROM user_lists ul
                        LEFT JOIN list_items li ON ul.list_id = li.list_id
                        LEFT JOIN items i ON li.item_id = i.id
                        LEFT JOIN items_complete_view v ON li.item_id = v.id
                        WHERE ul.user_id = %s
                    ) ranked
                    WHERE rn <= 10
                    ORDER BY list_id, rn
                """
                cursor.execute(query, (internal_user_id,))
                rows = cursor.fetchall()

            lists = {}
            list_order = []
            for row in rows:
                list_id = row['list_id']
                if list_id not in lists:
                    lists[list_id] = {
                        "list_id": list_id,
                        "list_name": row['list_name'],
                        "img_links": []
                    }
                    list_order.append(list_id)
                if row['id'] is not None:
                    lists[list_id]["img_links"].append(row['img_link'])

            logger.info(f"Retrieved user lists: list_count={len(list_order)} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
            return {
                "passed": True,
                "lists": [lists[lid] for lid in list_order]
            }

        except Exception as e:
            logger.error(f"Failed to get user lists: step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "get_user_lists", current_step, user_id=user_id)

    def add_item_to_list(self, user_id, list_id, item_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_connection_context() as connection:
                cursor = connection.cursor(dictionary=True)
                try:
                    current_step = "resolve_user_id"
                    internal_user_id = resolve_user_id(cursor, user_id)

                    current_step = "verify_list_ownership"
                    cursor.execute(
                        "SELECT list_id FROM user_lists WHERE list_id = %s AND user_id = %s",
                        (list_id, internal_user_id)
                    )
                    if not cursor.fetchone():
                        logger.warning(f"List not found for user, skipping add: list_id={list_id} item_id={item_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                        return {"passed": True, "not_found": True}

                    current_step = "check_item_in_list"
                    cursor.execute(
                        "SELECT item_id FROM list_items WHERE list_id = %s AND item_id = %s",
                        (list_id, item_id)
                    )
                    if cursor.fetchone():
                        logger.info(f"Item already in list, skipping add: list_id={list_id} item_id={item_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                        return {"passed": True, "not_found": False, "already_exists": True, "item_id": item_id}

                    current_step = "insert_list_item"
                    cursor.execute(
                        "INSERT INTO list_items (item_id, list_id) VALUES (%s, %s)",
                        (item_id, list_id)
                    )
                    connection.commit()

                    logger.info(f"Added item to list: list_id={list_id} item_id={item_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": False, "already_exists": False, "item_id": item_id}
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    cursor.close()

        except Exception as e:
            logger.error(f"Failed to add item to list: list_id={list_id} item_id={item_id} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "add_item_to_list", current_step, user_id=user_id, list_id=list_id, item_id=item_id)

    def get_lists_containing_item(self, user_id, item_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_cursor_context(dictionary=True) as cursor:
                current_step = "resolve_user_id"
                internal_user_id = resolve_user_id(cursor, user_id)

                current_step = "fetch_lists_containing_item"
                cursor.execute(
                    """
                    SELECT ul.list_id, ul.list_name
                    FROM user_lists ul
                    INNER JOIN list_items li ON li.list_id = ul.list_id
                    WHERE ul.user_id = %s AND li.item_id = %s
                    ORDER BY ul.list_name
                    """,
                    (internal_user_id, item_id)
                )
                rows = cursor.fetchall()

            logger.info(f"Retrieved lists containing item: item_id={item_id} list_count={len(rows)} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
            return {"passed": True, "lists": rows}

        except Exception as e:
            logger.error(f"Failed to get lists containing item: item_id={item_id} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "get_lists_containing_item", current_step, user_id=user_id, item_id=item_id)

    def remove_item_from_list(self, user_id, list_id, item_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_connection_context() as connection:
                cursor = connection.cursor(dictionary=True)
                try:
                    current_step = "resolve_user_id"
                    internal_user_id = resolve_user_id(cursor, user_id)

                    current_step = "verify_list_ownership"
                    cursor.execute(
                        "SELECT list_id FROM user_lists WHERE list_id = %s AND user_id = %s",
                        (list_id, internal_user_id)
                    )
                    if not cursor.fetchone():
                        logger.warning(f"List not found for user, skipping remove: list_id={list_id} item_id={item_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                        return {"passed": True, "not_found": True}

                    current_step = "delete_list_item"
                    cursor.execute(
                        "DELETE FROM list_items WHERE list_id = %s AND item_id = %s",
                        (list_id, item_id)
                    )
                    connection.commit()

                    logger.info(f"Removed item from list: list_id={list_id} item_id={item_id} rows_deleted={cursor.rowcount} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": False}
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    cursor.close()

        except Exception as e:
            logger.error(f"Failed to remove item from list: list_id={list_id} item_id={item_id} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "remove_item_from_list", current_step, user_id=user_id, list_id=list_id, item_id=item_id)

    def create_list(self, user_id, list_name):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_connection_context() as connection:
                cursor = connection.cursor(dictionary=True)
                try:
                    current_step = "resolve_user_id"
                    internal_user_id = resolve_user_id(cursor, user_id)

                    current_step = "insert_list"
                    cursor.execute(
                        "INSERT INTO user_lists (list_name, user_id) VALUES (%s, %s)",
                        (list_name, internal_user_id)
                    )
                    list_id = cursor.lastrowid
                    connection.commit()

                    # List names are user-entered, so only the generated ID is logged
                    logger.info(f"Created list: list_id={list_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "list_id": list_id, "list_name": list_name}
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    cursor.close()

        except Exception as e:
            logger.error(f"Failed to create list: step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "create_list", current_step, user_id=user_id, list_name=list_name)
        
    def delete_list(self, user_id, list_id):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_connection_context() as connection:
                cursor = connection.cursor(dictionary=True)
                try:
                    current_step = "resolve_user_id"
                    internal_user_id = resolve_user_id(cursor, user_id)

                    current_step = "verify_list_ownership"
                    cursor.execute(
                        "SELECT list_id FROM user_lists WHERE list_id = %s AND user_id = %s",
                        (list_id, internal_user_id)
                    )
                    if not cursor.fetchone():
                        logger.warning(f"List not found for user, skipping delete: list_id={list_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                        return {"passed": True, "not_found": True}

                    current_step = "delete_list_items"
                    cursor.execute(
                        "DELETE FROM list_items WHERE list_id = %s",
                        (list_id,)
                    )
                    list_items_deleted = cursor.rowcount

                    current_step = "delete_list"
                    cursor.execute(
                        "DELETE FROM user_lists WHERE list_id = %s AND user_id = %s",
                        (list_id, internal_user_id)
                    )
                    connection.commit()

                    logger.info(f"Deleted list: list_id={list_id} list_items={list_items_deleted} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": False}
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    cursor.close()

        except Exception as e:
            logger.error(f"Failed to delete list: list_id={list_id} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "delete_list", current_step, user_id=user_id, list_id=list_id)

    def change_list_name(self, user_id, list_id, new_list_name):
        start = time.perf_counter()
        current_step = None
        try:
            with self.get_connection_context() as connection:
                cursor = connection.cursor(dictionary=True)
                try:
                    current_step = "resolve_user_id"
                    internal_user_id = resolve_user_id(cursor, user_id)

                    current_step = "rename_list"
                    cursor.execute(
                        "UPDATE user_lists SET list_name = %s WHERE list_id = %s AND user_id = %s",
                        (new_list_name, list_id, internal_user_id)
                    )
                    rows_updated = cursor.rowcount
                    connection.commit()

                    if rows_updated == 0:
                        # MySQL also reports 0 rows when the name is unchanged, so check the list really is missing
                        current_step = "verify_list_ownership"
                        cursor.execute(
                            "SELECT list_id FROM user_lists WHERE list_id = %s AND user_id = %s",
                            (list_id, internal_user_id)
                        )
                        if not cursor.fetchone():
                            logger.warning(f"List not found for user, skipping rename: list_id={list_id} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                            return {"passed": True, "not_found": True}

                    logger.info(f"Renamed list: list_id={list_id} rows_updated={rows_updated} duration_ms={(time.perf_counter() - start) * 1000:.0f}")
                    return {"passed": True, "not_found": False, "list_id": list_id, "list_name": new_list_name}
                except Exception:
                    connection.rollback()
                    raise
                finally:
                    cursor.close()

        except Exception as e:
            logger.error(f"Failed to rename list: list_id={list_id} step={current_step} duration_ms={(time.perf_counter() - start) * 1000:.0f} {self._error_log_fields(e)}")
            return self._failure_response(e, "change_list_name", current_step, user_id=user_id, list_id=list_id, new_list_name=new_list_name)
