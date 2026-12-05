from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Identity, MetaData
from sqlalchemy.orm import DeclarativeBase, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_N_name)s",
        "uq": "uq_%(table_name)s_%(column_0_N_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


def identity_pk():
    return mapped_column(BigInteger, Identity(), primary_key=True)


def ref(target: str, *, primary_key: bool = False, unique: bool = False):
    return mapped_column(
        BigInteger,
        ForeignKey(target, ondelete="RESTRICT", onupdate="RESTRICT"),
        primary_key=primary_key,
        unique=unique,
    )


def nonblank(column: str) -> CheckConstraint:
    return CheckConstraint(f"{column} ~ '[^[:space:]]'", name=f"{column}_nonblank")


def one_of(column: str, *values: str) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ({', '.join(repr(str(value)) for value in values)})", name=column)


def active_status() -> CheckConstraint:
    return one_of("status", "Active", "Inactive")


def nonnegative_amount(column: str) -> CheckConstraint:
    return CheckConstraint(f"{column} >= 0 AND {column} <> 'NaN'::numeric", name=f"{column}_nonnegative")
