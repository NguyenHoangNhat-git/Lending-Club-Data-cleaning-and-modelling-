import pandas as pd
import numpy as np
import re


def load(path: str = "data/accepted_2007_to_2018Q4.csv.gz") -> pd.DataFrame:
    """Read the csv.gz in chunks, keeping only 36-month loans issued 2012-2015"""
    chunks = []
    for chunk in pd.read_csv(path, chunksize=200_000, low_memory=False):
        chunk = chunk[chunk["term"].str.strip() == "36 months"]
        year = pd.to_datetime(chunk["issue_d"], format="%b-%Y", errors="coerce").dt.year
        chunks.append(chunk[year.between(2012, 2015)])
    return pd.concat(chunks, ignore_index=True)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Take in a full raw DataFrame and return a cleaned DataFrame"""
    df = filter_cols(raw)
    df = filter_rows(df)

    df = cols_str_to_num(df)
    df = optimize_num_cols(df)
    df = parse_str(df)
    df = remove_outliers(df)

    for col in [
        "issue_d",
        "earliest_cr_line",
        "last_pymnt_d",
        "next_pymnt_d",
        "last_credit_pull_d",
    ]:
        assert pd.api.types.is_datetime64_any_dtype(df[col]), f"{col} is not datetime"
    assert df["id"].is_unique
    assert df["emp_length"].dropna().between(0, 10).all()
    assert df["grade"].dropna().between(1, 7).all()
    assert df["term_month"].dropna().isin([36, 60]).all()
    for col in ["pymnt_plan", "hardship_flag", "debt_settlement_flag"]:
        assert df[col].dropna().isin([0, 1]).all(), f"{col} not binary"
    assert (df["annual_inc"].dropna() < 50_000_000).all()
    assert (df["revol_util"].dropna() < 200).all()
    title_counts = df["emp_title"].value_counts().drop("other", errors="ignore")
    assert (title_counts >= 1000).all(), "rare titles were not grouped"
    assert df["emp_title"].notna().all()
    return df


def filter_cols(df: pd.DataFrame, threshold: float = 0.1) -> pd.DataFrame:
    """Take in a DataFrame, drop the redundant columns (where percentage of non-na values < threshold)
    and return a new DataFrame as a result"""
    kept = df.notna().mean(axis=0) > threshold
    df = df.loc[:, kept]
    # print(f"Dropped {(~kept).sum()} columns")
    return df


def filter_rows(df: pd.DataFrame, threshold: float = 0.5) -> pd.DataFrame:
    """Take in a DataFrame, drop the redundant columns (where percentage of non-na values < threshold)
    and return a new DataFrame as a result"""
    kept = df.notna().mean(axis=1) > threshold
    df = df.loc[kept]
    return df


def cols_str_to_num(df: pd.DataFrame) -> pd.DataFrame:
    """Take in a DataFrame, select some text columns and convert some to numeric"""
    df["emp_length"] = (
        df["emp_length"]
        .map(
            {
                "10+ years": 10,
                "9 years": 9,
                "8 years": 8,
                "7 years": 7,
                "6 years": 6,
                "5 years": 5,
                "4 years": 4,
                "3 years": 3,
                "2 years": 2,
                "1 year": 1,
                "< 1 year": 0,
            }
        )
        .fillna(0)
    )
    df["sub_grade"] = df["sub_grade"].apply(lambda e: int(e[1]))
    df["grade"] = df["grade"].map(
        {
            "A": 1,
            "B": 2,
            "C": 3,
            "D": 4,
            "E": 5,
            "F": 6,
            "G": 7,
        }
    )
    df["pymnt_plan"] = df["pymnt_plan"].map(
        {
            "y": 1,
            "n": 0,
        }
    )
    df["hardship_flag"] = df["hardship_flag"].map(
        {
            "Y": 1,
            "N": 0,
        }
    )
    df["debt_settlement_flag"] = df["debt_settlement_flag"].map(
        {
            "Y": 1,
            "N": 0,
        }
    )
    df["term"] = df["term"].map(
        {
            " 36 months": 36,
            " 60 months": 60,
        }
    )
    df.rename(columns={"term": "term_month"}, inplace=True)

    # TARGET COLUMN : loan_status
    excluded_statuses = [
        "Current",
        "Late (31-120 days)",
        "In Grace Period",
        "Late (16-30 days)",
    ]
    df = df.query("loan_status not in @excluded_statuses")
    df["loan_status"] = df["loan_status"].map(
        {
            "Fully Paid": 0,
            "Does not meet the credit policy. Status:Fully Paid": 0,
            "Charged Off": 1,
            "Default": 1,
            "Does not meet the credit policy. Status:Charged Off": 1,
        }
    )

    return df


def optimize_num_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Take in a DataFrame, reduce the size of numerical columns, by converting float->int,
    lower the precision of float and/or downcasting int"""

    def shrink(text):
        non_na = text.dropna()
        if non_na.empty:
            return text
        if (non_na % 1 == 0).all():
            lowest, highest = non_na.min(), non_na.max()
            for t in (
                ["UInt8", "UInt16", "UInt32", "UInt64"]
                if lowest >= 0
                else ["Int8", "Int16", "Int32", "Int64"]
            ):
                if (
                    np.iinfo(t.lower()).min <= lowest
                    and highest <= np.iinfo(t.lower()).max
                ):
                    return text.astype(t)
        elif non_na.abs().max() <= np.finfo("float32").max:
            return text.astype("float32")
        return text

    float_cols = df.select_dtypes(include="float").columns
    df[float_cols] = df[float_cols].apply(shrink)
    return df


def parse_str(df: pd.DataFrame) -> pd.DataFrame:
    """Take in a DataFrame and parse its text columns"""
    non_num_cols = df.select_dtypes(exclude="number").columns
    df[non_num_cols] = df[non_num_cols].apply(parse_date)
    df = remove_unique_categorical_values(df)
    return df


def parse_date(s: str):
    """Try to parse str to datetime in the format `%b-%Y`, for example Dec-2026"""
    try:
        return pd.to_datetime(s.str.strip(), format="%b-%Y")
    except (ValueError, TypeError):
        return s


def remove_unique_categorical_values(
    df: pd.DataFrame, threshold: int = 1000
) -> pd.DataFrame:
    """Take in a DataFrame, for a couple str columns, group a couple common titles, and
    remove catgorical values that have low frequency (< threshold)"""
    # Group job titles
    df["emp_title"] = df["emp_title"].str.strip().str.lower()
    title_rules = {
        "engineer": r"engineer",
        "manager": r"manager",
        "sale": r"sale",
        "nurse": r"nurse|\brn\b",
        "driver": r"driver",
        "attorney": r"attorney",
        "assistant": r"assistant",
        "teacher": r"teacher",
        "analyst": r"analyst",
        "supervisor": r"supervisor",
        "president": r"president",
        "consultant": r"consultant",
        "owner": r"owner",
        "security": r"guard|security",
        "law enforcement": r"officer",
        "army": r"active duty|sergeant",
        "banker": r"bank",
        "technician": r"technician",
        "programmer": r"developer|coder|programmer",
        "cashier": r"cashier",
        "therapist": r"therapist",
        "marketing": r"marketing",
        "finance": r"finance",
    }
    compiled_rules = {
        group: re.compile(pattern) for group, pattern in title_rules.items()
    }

    def group_title(title):
        for group, pattern in compiled_rules.items():
            if pattern.search(title):
                return group
        return title

    df["emp_title"] = df["emp_title"].fillna("other").apply(group_title)

    # Remove low frequency titles
    counts = df["emp_title"].value_counts().drop("other", errors="ignore")
    df["emp_title"] = df["emp_title"].where(
        df["emp_title"].map(counts) >= threshold, "other"
    )
    return df


def remove_outliers(df: pd.DataFrame) -> pd.DataFrame:
    """Takes in a DataFrame, for a couple numerical columns, remove some rows that have abnormally
    high for low values"""
    df = df[df["annual_inc"] < 50_000_000]
    df = df[df["revol_util"] < 200]
    return df


def save_as_parquet(df: pd.DataFrame, path: str = "data/clean.parquet"):
    """Save the cleaned data as parquet"""
    df["id"] = df["id"].astype(str)
    df.to_parquet(path, engine="pyarrow", compression="zstd")


def load_parquet(df: pd.DataFrame, path: str = "data/cleaned_data.parquet"):
    """Load the cleaned data from a .parquet file"""
    return pd.read_parquet(path)
