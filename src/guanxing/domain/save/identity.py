"""存档行 ID 与账号的对应规则。"""

import hashlib


def save_id_for_account(account: str) -> str:
    """save 表主键 = md5(账号)。"""
    return hashlib.md5((account or '').encode('utf-8')).hexdigest()
