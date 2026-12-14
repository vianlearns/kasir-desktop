from pydantic import BaseModel, ConfigDict, Field, ValidationError


class ProductInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=160)
    sku: str = Field(min_length=1, max_length=60)
    barcode: str = Field(default="", max_length=80)
    category_id: int | None = None
    unit: str = Field(default="pcs", min_length=1, max_length=30)
    price: int = Field(ge=0)
    cost: int = Field(ge=0)
    active: bool = True


class SupplierInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=140)
    phone: str = Field(default="", max_length=50)
    address: str = Field(default="", max_length=4000)
    notes: str = Field(default="", max_length=4000)
    active: bool = True


def validate_input(schema, values: dict):
    try:
        return schema.model_validate(values)
    except ValidationError as exc:
        first = exc.errors()[0]
        field = ".".join(str(x) for x in first["loc"])
        raise ValueError(f"Periksa {field}: {first['msg']}.") from None

