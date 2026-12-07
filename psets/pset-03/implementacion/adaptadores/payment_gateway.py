from contextlib import closing
from pathlib import Path
import sqlite3

from casos_de_uso.ports import LostReply, PaymentDeclined
from dominio.guarantee import Money


class SimulatedPaymentGateway:
    def __init__(self) -> None:
        self.charges: dict[str, Money] = {}
        self.refunds: dict[str, tuple[str, Money]] = {}
        self.lost_replies = 0
        self.decline = False

    def charge(self, key: str, amount: Money) -> None:
        if key not in self.charges and self.decline:
            raise PaymentDeclined("Payment declined")
        if self.charges.setdefault(key, amount) != amount:
            raise ValueError("Gateway charge key reused with another amount")
        if self.lost_replies:
            self.lost_replies -= 1
            raise LostReply("Gateway response lost")

    def charged_amount(self, key: str) -> Money | None:
        return self.charges.get(key)

    def refund(self, key: str, charge_key: str, amount: Money) -> None:
        if self.charges.get(charge_key) != amount:
            raise ValueError("Refund does not match the original charge")
        if self.refunds.setdefault(key, (charge_key, amount)) != (charge_key, amount):
            raise ValueError("Gateway refund key reused")


class SQLitePaymentGateway(SimulatedPaymentGateway):
    """Store the simulated provider's ledger independently of the application transaction."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = path
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS charges (key TEXT PRIMARY KEY, cents INTEGER NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS refunds (key TEXT PRIMARY KEY, charge_key TEXT NOT NULL, cents INTEGER NOT NULL)"
            )
            self.charges.update((key, Money(cents)) for key, cents in connection.execute("SELECT * FROM charges"))
            self.refunds.update(
                (key, (charge_key, Money(cents)))
                for key, charge_key, cents in connection.execute("SELECT * FROM refunds")
            )

    def charged_amount(self, key: str) -> Money | None:
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute("SELECT cents FROM charges WHERE key = ?", (key,)).fetchone()
        return Money(row[0]) if row is not None else None

    def charge(self, key: str, amount: Money) -> None:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT cents FROM charges WHERE key = ?", (key,)).fetchone()
            if row is None:
                if self.decline:
                    raise PaymentDeclined("Payment declined")
                connection.execute("INSERT INTO charges VALUES (?, ?)", (key, amount.cents))
            elif row[0] != amount.cents:
                raise ValueError("Gateway charge key reused with another amount")
        self.charges[key] = amount
        if self.lost_replies:
            self.lost_replies -= 1
            raise LostReply("Gateway response lost")

    def refund(self, key: str, charge_key: str, amount: Money) -> None:
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            charge = connection.execute("SELECT cents FROM charges WHERE key = ?", (charge_key,)).fetchone()
            if charge is None or charge[0] != amount.cents:
                raise ValueError("Refund does not match the original charge")
            row = connection.execute("SELECT charge_key, cents FROM refunds WHERE key = ?", (key,)).fetchone()
            if row is None:
                connection.execute("INSERT INTO refunds VALUES (?, ?, ?)", (key, charge_key, amount.cents))
            elif row != (charge_key, amount.cents):
                raise ValueError("Gateway refund key reused")
        self.refunds[key] = (charge_key, amount)
