import pandera as pa
from pandera import Column, DataFrameSchema, Check

lap_schema = DataFrameSchema(
    columns={
        "Driver": Column(str, nullable=False),
        "DriverNumber": Column(str, nullable=True),
        "Team": Column(str, nullable=True),
        "LapNumber": Column(int, checks=Check.greater_than(0), nullable=False),
        "LapTime_s": Column(
            float,
            checks=[Check.greater_than(0), Check.less_than(300)],  # <5 min lap
            nullable=False,
        ),
        "Sector1Time_s": Column(float, nullable=True),
        "Sector2Time_s": Column(float, nullable=True),
        "Sector3Time_s": Column(float, nullable=True),
        "Compound": Column(
            str,
            checks=Check.isin(["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET", "UNKNOWN", "TEST_UNKNOWN"]),
            nullable=True,
        ),
        "TyreLife": Column(float, checks=Check.greater_than_or_equal_to(0), nullable=True),
        "Stint": Column(float, nullable=True),
        "SpeedI1": Column(float, nullable=True),
        "SpeedI2": Column(float, nullable=True),
        "SpeedFL": Column(float, nullable=True),
        "SpeedST": Column(float, nullable=True),
        "IsPersonalBest": Column(bool, nullable=True),
        "year": Column(int, checks=Check.in_range(2018, 2030), nullable=False),
        "round": Column(int, checks=Check.greater_than(0), nullable=False),
        "session": Column(str, checks=Check.isin(["Q", "R", "S", "SS", "SQ"]), nullable=False),
    },
    strict=False,  # allow extra columns without failing
    coerce=True,
)
