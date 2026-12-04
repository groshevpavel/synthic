"""Two generators with a foreign key. Used to test run order without a database."""

from typing import Annotated

from synthic import Field, Generator, Ref
from tests.conftest import Order, User


class UserGen(Generator):
    __model__ = User
    name: Annotated[str, Field(provider="name")]
    email: Annotated[str, Field(provider="email", unique=True)]


class OrderGen(Generator):
    __model__ = Order
    user_id: Annotated[int, Ref(User.id)]
    amount: Annotated[float, Field(provider="pyfloat")]
