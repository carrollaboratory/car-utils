"""Warehouse naming (all-lowercase LinkML gen-sqla names) for the loader and
for `warehouse_metadata`, against a model shaped like gen-sqla output."""

import importlib.util

import pytest
from sqlalchemy import (
    Column,
    MetaData,
    Table,
    Text,
    create_engine,
    insert,
    inspect,
    select,
)

from car_utils.linkml import (
    LinkMLModelLoader,
    prefixed_name,
    warehouse_metadata,
    warehouse_name,
)

FIXTURE = "tests/fixtures/cam_like_model.py"


def load(tmp_path, **kwargs):
    kwargs.setdefault("table_prefix", "{}")
    return LinkMLModelLoader(
        database_url="sqlite:///:memory:",
        model_as_file={"model_filename": FIXTURE},
        staging_dir=tmp_path,
        **kwargs,
    ).load()


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("AccessPolicy", "accesspolicy"),
        ("DOI", "doi"),
        ("ActivityDefinition_external_id", "activitydefinition_external_id"),
        (
            "ActivityDefinition_activity_definition_id",
            "activitydefinition_activity_definition_id",
        ),
        ("study_code", "study_code"),
    ],
)
def test_warehouse_name(name, expected):
    assert warehouse_name(name) == expected


def test_prefixed_name_accepts_format_string_or_plain_prefix():
    assert prefixed_name("tgt_{}", "widget") == "tgt_widget"
    assert prefixed_name("tgt_", "widget") == "tgt_widget"
    assert prefixed_name("{}", "widget") == "widget"


def test_default_prefix_no_longer_collapses_table_names(tmp_path):
    """Regression: the default 'tgt_' has no '{}', and str.format() used to
    rename every table to the literal 'tgt_'."""
    loader = load(tmp_path, table_prefix="tgt_")
    names = sorted(t.name for t in loader.module.Base.metadata.tables.values())
    assert names == [
        "tgt_accesspolicy",
        "tgt_investigator",
        "tgt_study",
        "tgt_study_program",
    ]


def test_loader_lowercases_columns_but_keeps_attribute_names(tmp_path):
    loader = load(tmp_path, schema_name="dev_include_access")
    StudyProgram = loader.get_model("StudyProgram")

    sql = str(select(StudyProgram.Study_study_id))
    assert sql == (
        "SELECT dev_include_access.study_program.study_study_id \n"
        "FROM dev_include_access.study_program"
    )
    assert '"' not in sql


def test_loader_can_keep_column_case(tmp_path):
    loader = load(tmp_path, lowercase_columns=False)
    sql = str(select(loader.get_model("StudyProgram").Study_study_id))
    assert 'study_program."Study_study_id"' in sql


def test_loader_round_trips_rows_through_renamed_columns(tmp_path):
    loader = load(tmp_path)
    metadata = loader.module.Base.metadata
    metadata.create_all(loader.engine)
    assert [c["name"] for c in inspect(loader.engine).get_columns("study_program")] == [
        "study_study_id",
        "program",
    ]

    Study = loader.get_model("Study")
    StudyProgram = loader.get_model("StudyProgram")
    with loader.create_session() as session:
        session.add(Study(study_id="sd-1", study_code="S1"))
        session.add(StudyProgram(Study_study_id="sd-1", program="INCLUDE"))
        session.commit()

    with loader.create_session() as session:
        study = session.scalars(select(Study)).one()
        assert [p.program for p in study.program] == ["INCLUDE"]


def test_dialect(tmp_path):
    assert load(tmp_path).dialect == "sqlite"


def test_dialect_before_load_raises():
    loader = LinkMLModelLoader(model_as_file={"model_filename": FIXTURE})
    with pytest.raises(RuntimeError):
        _ = loader.dialect


def source_metadata(tmp_path) -> MetaData:
    """A fresh, unpatched copy of the fixture model's metadata."""
    spec = importlib.util.spec_from_file_location("cam_like_model_src", FIXTURE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.Base.metadata


def test_warehouse_metadata_shape(tmp_path):
    source = source_metadata(tmp_path)
    wh = warehouse_metadata(source, schema="wh", exclude=["Investigator"])
    assert (
        "wh.investigator"
        not in warehouse_metadata(source, schema="wh", exclude=["investigator"]).tables
    )

    assert sorted(wh.tables) == ["wh.accesspolicy", "wh.study", "wh.study_program"]

    link = wh.tables["wh.study_program"]
    assert [c.name for c in link.columns] == ["study_study_id", "program"]
    assert [c.key for c in link.columns] == ["Study_study_id", "program"]
    assert [c.name for c in link.primary_key] == ["study_study_id", "program"]
    assert not link.foreign_keys
    assert not wh.tables["wh.study"].foreign_keys

    permission = wh.tables["wh.accesspolicy"].c.data_use_permission
    assert isinstance(permission.type, Text)
    assert not permission.nullable


def test_warehouse_metadata_leaves_source_alone(tmp_path):
    source = source_metadata(tmp_path)
    warehouse_metadata(source)
    assert "Study_program" in source.tables
    assert source.tables["Study_program"].c.Study_study_id.name == "Study_study_id"
    assert source.tables["Study_program"].foreign_keys


def test_warehouse_metadata_prefix():
    source = MetaData()
    Table("AccessPolicy", source, Column("access_policy_id", Text, primary_key=True))
    assert list(warehouse_metadata(source, table_prefix="tgt_").tables) == [
        "tgt_accesspolicy"
    ]


def test_warehouse_metadata_creates_and_loads(tmp_path):
    """Integer PKs get no sequence and enums no type: rows keyed by model
    attribute names insert as-is, with explicit ids."""
    wh = warehouse_metadata(source_metadata(tmp_path))
    engine = create_engine("sqlite:///:memory:")
    wh.create_all(engine)

    with engine.begin() as conn:
        conn.execute(
            insert(wh.tables["accesspolicy"]),
            [{"access_policy_id": "ap-1", "data_use_permission": "NOT-IN-ENUM"}],
        )
        conn.execute(insert(wh.tables["investigator"]), [{"id": 7, "name": "X"}])
        conn.execute(
            insert(wh.tables["study_program"]),
            [{"Study_study_id": "sd-missing", "program": "P"}],  # no FK to enforce
        )
        rows = conn.execute(select(wh.tables["study_program"])).all()
    assert rows == [("sd-missing", "P")]
    assert not wh.tables["investigator"].c.id.autoincrement
