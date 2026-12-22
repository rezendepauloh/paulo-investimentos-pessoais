from .data_loader import (
    get_budget_data,
    get_orders_data,
    sync_google_sheets_to_sqlite,
    sync_fundamental_data_from_yfinance,
    append_transactions_to_sheets,
    get_budget_spreadsheet_id_for_year,
    get_all_budget_spreadsheets,
    get_all_editable_spreadsheets,
    update_worksheet_from_dataframe,
    clean_currency,
    clean_float,
    clean_int,
    clean_percent_or_float,
    TERMOS_CONTABEIS,
)
from .analytics import (
    calculate_portfolio_holdings,
    get_historical_performance,
    get_current_prices,
    get_usd_brl_rate,
    get_historical_cdi,
    get_historical_ipca,
    get_bcb_status,
    clear_bcb_cache,
    normalize_ticker,
    is_valid_yfinance_ticker,
)
from .cache import (
    ttl_cache,
    resource_cache,
    clear_data_caches,
    clear_resource_caches,
    clear_all_caches,
    get_cache_stats,
)

from .ai_allocator import generate_allocation_tips
from .deduplication import generate_transaction_hash, identify_duplicates
from .ingestion_parser import parse_ofx, parse_csv, parse_receipt_image
from .parsers import parse_bank_file, get_parser, UI_INSTITUTION_OPTIONS, get_institution_guidelines
from .credit_card_projection import (
    calculate_credit_card_projections,
    extract_installment_info,
    calculate_credit_card_health_indicators,
    generate_credit_card_diagnosis,
)
from .fundamental_analysis import calculate_fundamental_ratios, generate_fundamental_diagnosis
from .portfolio_health import (
    calculate_portfolio_health_indicators,
    generate_portfolio_health_diagnosis,
    calculate_portfolio_rebalancing,
)
from .monthly_ledger import (
    build_annual_dossier,
    build_monthly_ledger,
    compute_previous_month_comparison,
    format_month_label,
    get_available_months,
    get_available_years,
    get_month_filter_options,
    get_previous_month,
)
from .pluggy_service import PluggyService

__all__ = [
    "get_budget_data",
    "get_orders_data",
    "sync_google_sheets_to_sqlite",
    "sync_fundamental_data_from_yfinance",
    "append_transactions_to_sheets",
    "get_budget_spreadsheet_id_for_year",
    "get_all_budget_spreadsheets",
    "get_all_editable_spreadsheets",
    "update_worksheet_from_dataframe",
    "clean_currency",
    "clean_float",
    "clean_int",
    "clean_percent_or_float",
    "TERMOS_CONTABEIS",
    "calculate_portfolio_holdings",
    "get_historical_performance",
    "get_current_prices",
    "get_usd_brl_rate",
    "get_historical_cdi",
    "get_historical_ipca",
    "get_bcb_status",
    "clear_bcb_cache",
    "ttl_cache",
    "resource_cache",
    "clear_data_caches",
    "clear_resource_caches",
    "clear_all_caches",
    "get_cache_stats",
    "normalize_ticker",
    "is_valid_yfinance_ticker",
    "generate_allocation_tips",
    "generate_transaction_hash",
    "identify_duplicates",
    "parse_ofx",
    "parse_csv",
    "parse_receipt_image",
    "parse_bank_file",
    "get_parser",
    "UI_INSTITUTION_OPTIONS",
    "get_institution_guidelines",
    "calculate_fundamental_ratios",
    "generate_fundamental_diagnosis",
    "calculate_credit_card_health_indicators",
    "generate_credit_card_diagnosis",
    "calculate_portfolio_health_indicators",
    "generate_portfolio_health_diagnosis",
    "calculate_portfolio_rebalancing",
    "build_annual_dossier",
    "build_monthly_ledger",
    "compute_previous_month_comparison",
    "format_month_label",
    "get_available_months",
    "get_available_years",
    "get_month_filter_options",
    "get_previous_month",
    "PluggyService",
]

from .async_tasks import (
    start_background_task,
    is_task_running,
    get_task_result,
    get_task_logs,
    get_task_state,
    clear_task_state,
)


