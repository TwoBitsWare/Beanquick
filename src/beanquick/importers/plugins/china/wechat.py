"""
WeChat Import Module

This module provides a comprehensive importer for WeChat statements in both Excel and CSV formats.
It implements the BeanquickImporter interface to work directly with
TransactionData objects and handles the complex WeChat export formats.
"""

import csv
import logging
from pathlib import Path
from typing import Set, List, Optional
from datetime import datetime
from decimal import Decimal

import openpyxl

from ...core.abc import BeanquickImporter
from ...core.exceptions import DataExtractionError
from ...core.data import TransactionData, ImporterMetadata, ImporterCapability
from ...importer_utils import detect_file_encoding

logger = logging.getLogger(__name__)

class WeChatImporter(BeanquickImporter):
    """Comprehensive importer for WeChat statements in Excel and CSV formats.
    
    This importer implements the BeanquickImporter interface to work directly
    with TransactionData objects. It identifies WeChat files by checking
    for specific Chinese column headers and handles the complex multi-section
    format of WeChat export files.
    
    Supported formats:
    - Excel (.xlsx): Native WeChat export format
    - CSV (.csv): Alternative export format with same structure
    
    Expected structure:
    - Complex header section with metadata (first 15-17 rows)
    - Headers: 交易时间, 交易类型, 交易对方, 商品, 收/支, 金额(元), 支付方式, 当前状态, 交易单号, 商户单号, 备注
    - Date format: YYYY-MM-DD HH:MM:SS
    - Amount format: ¥XX.XX (with ¥ symbol)
    - Transaction direction: 收入/支出/中性交易
    """
    
    # Expected column headers for WeChat Excel files
    EXPECTED_HEADERS: Set[str] = {'交易时间', '交易类型', '交易对方', '商品', '收/支', '金额(元)'}
    
    # Additional headers that help with identification
    SECONDARY_HEADERS: Set[str] = {'支付方式', '当前状态', '交易单号', '商户单号', '备注'}
    
    # WeChat-specific indicators for file identification
    WECHAT_INDICATORS: List[str] = [
        '微信支付账单明细',  # WeChat payment bill details
        '微信昵称',         # WeChat nickname
        '微信红包',         # WeChat red packet
        '微信支付',         # WeChat payment
    ]
    
    # Key headers used to identify the data section in WeChat files
    DATA_IDENTIFICATION_HEADERS: Set[str] = {'交易时间', '交易对方', '金额(元)'}
    
    def __init__(self, default_account: str = "Assets:WeChat"):
        """Initialize the WeChat importer.
        
        Args:
            default_account: The default account name to use for transactions.
                           Defaults to "Assets:WeChat"
        """
        super().__init__(default_account)
        self.metadata = ImporterMetadata(
            name="WeChat Importer",
            icon="wechat_pay_logo.svg",
            description="Import WeChat transaction files (Excel and CSV)",
            region="china",
            institution="wechat",
            supported_file_types={".xlsx", ".csv"},
            capabilities={
                ImporterCapability.BASIC_TRANSACTIONS,
                ImporterCapability.DIGITAL_WALLET
            },
            default_account_prefix="Assets:WeChat",
            currency="CNY",
            priority=10
        )
        logger.debug(f"Initialized WeChatImporter with account: {default_account}")
    
    def _contains_data_headers(self, text: str) -> bool:
        """Check if text contains all required data identification headers.
        
        Args:
            text: Text to check for headers
            
        Returns:
            bool: True if all data identification headers are present
        """
        return all(header in text for header in self.DATA_IDENTIFICATION_HEADERS)
    
    def _perform_wechat_identification(self, headers: List[str], has_wechat_indicators: bool, 
                                     file_path: Path, file_type: str) -> bool:
        """Common logic for identifying WeChat files based on headers and indicators.
        
        Args:
            headers: List of column headers found in the file
            has_wechat_indicators: Whether WeChat-specific indicators were found
            file_path: Path object for the file being identified
            file_type: Type of file being identified (for logging)
            
        Returns:
            bool: True if file is identified as WeChat format
        """
        cleaned_headers = {header.strip() for header in headers if header.strip()}
        
        has_required_headers = self.EXPECTED_HEADERS.issubset(cleaned_headers)
        
        has_secondary_headers = bool(self.SECONDARY_HEADERS.intersection(cleaned_headers))
        
        is_wechat = has_required_headers and (has_secondary_headers or has_wechat_indicators)
        
        if is_wechat:
            logger.info(f"File {file_path.name} identified as WeChat {file_type}")
        else:
            logger.debug(f"File {file_path.name} rejected: missing required headers or indicators. "
                       f"Required: {self.EXPECTED_HEADERS}, Secondary: {self.SECONDARY_HEADERS}, "
                       f"Found: {cleaned_headers}")
        
        return is_wechat
    
    def _find_csv_data_start_line(self, filepath: str, encoding: str) -> Optional[int]:
        """Find the line number where the actual CSV data starts.
        
        WeChat CSV files have a complex header section with metadata.
        This method finds where the actual transaction data begins.
        
        Args:
            filepath: String path to the file to analyze
            encoding: File encoding to use
            
        Returns:
            Optional[int]: Line number where data starts, or None if not found
        """
        try:
            with open(filepath, 'r', encoding=encoding) as f:
                for line_num, line in enumerate(f, 1):
                    if self._contains_data_headers(line):
                        logger.debug(f"Found CSV data header at line {line_num}")
                        return line_num
            
            logger.debug("Could not find CSV data header line in file")
            return None
            
        except Exception as e:
            logger.debug(f"Error finding CSV data start line: {e}")
            return None
    
    def _check_wechat_indicators_csv(self, filepath: str, encoding: str) -> bool:
        """Check for WeChat-specific indicators in the CSV file.
        
        This method looks for content patterns that are specific to WeChat
        export files to increase identification confidence.
        
        Args:
            filepath: String path to the file
            encoding: File encoding to use
            
        Returns:
            bool: True if WeChat indicators are found
        """
        try:
            with open(filepath, 'r', encoding=encoding) as f:
                content = ''.join(f.readline() for _ in range(15))
                
                for indicator in self.WECHAT_INDICATORS:
                    if indicator.lower() in content.lower():
                        logger.debug(f"Found WeChat indicator: {indicator}")
                        return True
                
                return False
                
        except Exception as e:
            logger.debug(f"Error checking WeChat indicators: {e}")
            return False
    
    def _find_data_start_row(self, worksheet) -> Optional[int]:
        """Find the row number where the actual Excel data starts.
        
        WeChat Excel files have a complex header section with metadata.
        This method finds where the actual transaction data begins.
        
        Args:
            worksheet: openpyxl worksheet object
            
        Returns:
            Optional[int]: Row number where data starts (1-indexed), or None if not found
        """
        try:
            if worksheet is None:
                return None
                
            for row_num in range(1, min(worksheet.max_row + 1, 30)):  # Check first 30 rows
                row_values = [
                    str(worksheet.cell(row=row_num, column=col_num).value or '').strip()
                    for col_num in range(1, min(worksheet.max_column + 1, 15))  # Check first 15 columns
                ]
                row_text = ' '.join(row_values)
                
                if self._contains_data_headers(row_text):
                    logger.debug(f"Found data header at row {row_num}")
                    return row_num
            
            logger.debug("Could not find data header row in worksheet")
            return None
            
        except Exception as e:
            logger.debug(f"Error finding data start row: {e}")
            return None
    
    def _check_wechat_indicators(self, worksheet) -> bool:
        """Check for WeChat-specific indicators in the worksheet.
        
        This method looks for content patterns that are specific to WeChat
        export files to increase identification confidence.
        
        Args:
            worksheet: openpyxl worksheet object
            
        Returns:
            bool: True if WeChat indicators are found
        """
        try:
            content_parts = []
            for row_num in range(1, min(worksheet.max_row + 1, 16)):
                for col_num in range(1, min(worksheet.max_column + 1, 5)):
                    cell_value = worksheet.cell(row=row_num, column=col_num).value
                    if cell_value:
                        content_parts.append(str(cell_value))
            
            content = ' '.join(content_parts).lower()
            
            for indicator in self.WECHAT_INDICATORS:
                if indicator.lower() in content:
                    logger.debug(f"Found WeChat indicator: {indicator}")
                    return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Error checking WeChat indicators: {e}")
            return False

    def identify(self, filepath: str) -> bool:
        """Identifies WeChat files (Excel and CSV) by checking headers efficiently.
        
        This method performs identification by:
        1. Checking if the file has a .xlsx or .csv extension
        2. Opening the file and searching for WeChat-specific headers
        3. Handling the complex multi-section format of WeChat files
        4. Returning False for any errors without raising exceptions
        
        Args:
            filepath: String path to the file to identify
            
        Returns:
            bool: True if this importer can handle the file, False otherwise
        """
        try:
            file_path = Path(filepath)
            
            if file_path.suffix.lower() not in {'.xlsx', '.csv'}:
                logger.debug(f"File {file_path.name} rejected: not an Excel or CSV file")
                return False
            
            if not file_path.exists() or not file_path.is_file():
                logger.debug(f"File {filepath} rejected: does not exist or is not a file")
                return False
            
            if file_path.suffix.lower() == '.xlsx':
                return self._identify_excel_file(filepath, file_path)
            
            elif file_path.suffix.lower() == '.csv':
                return self._identify_csv_file(filepath, file_path)
            
            return False
            
        except PermissionError:
            logger.debug(f"File {filepath} rejected: permission denied")
            return False
        except Exception as e:
            logger.debug(f"File {filepath} rejected due to error during identification: {e}")
            return False
    
    def _identify_excel_file(self, filepath: str, file_path: Path) -> bool:
        """Identify Excel WeChat files."""
        try:
            workbook = openpyxl.load_workbook(filepath)
            worksheet = workbook.active
        except Exception as e:
            logger.debug(f"File {file_path.name} rejected: could not open as Excel file: {e}")
            return False
        
        data_start_row = self._find_data_start_row(worksheet)
        if data_start_row is None:
            logger.debug(f"File {file_path.name} rejected: could not find Excel data section")
            return False
        
        try:
            headers = []
            if worksheet is not None:
                for col_num in range(1, worksheet.max_column + 1):
                    cell_value = worksheet.cell(row=data_start_row, column=col_num).value
                    if cell_value:
                        headers.append(str(cell_value).strip())
                    else:
                        headers.append('')
        except Exception as e:
            logger.debug(f"File {file_path.name} rejected: error reading headers: {e}")
            return False
        
        has_wechat_indicators = self._check_wechat_indicators(worksheet)
        
        return self._perform_wechat_identification(headers, has_wechat_indicators, file_path, "Excel")
    
    def _identify_csv_file(self, filepath: str, file_path: Path) -> bool:
        """Identify CSV WeChat files."""
        try:
            encoding = detect_file_encoding(filepath, self.__class__.__name__)
            logger.debug(f"Using encoding {encoding} for file {file_path.name}")
        except DataExtractionError:
            logger.debug(f"File {file_path.name} rejected: could not detect encoding")
            return False
        
        data_start_line = self._find_csv_data_start_line(filepath, encoding)
        if data_start_line is None:
            logger.debug(f"File {file_path.name} rejected: could not find CSV data section")
            return False
        
        with open(filepath, 'r', encoding=encoding) as f:
            for _ in range(data_start_line - 1):
                next(f, None)
            
            header_line = next(f, '')
            if not header_line:
                logger.debug(f"File {file_path.name} rejected: empty header line")
                return False
            
            headers = next(csv.reader([header_line]), [])
        
        has_wechat_indicators = self._check_wechat_indicators_csv(filepath, encoding)
        
        return self._perform_wechat_identification(headers, has_wechat_indicators, file_path, "CSV")
    
    def _parse_transaction_date(self, datetime_str: str, row_identifier: str, filepath: str) -> datetime:
        """Parse transaction datetime string into datetime object.
        
        Args:
            datetime_str: The datetime string to parse
            row_identifier: Identifier for the row (for error reporting)
            filepath: File path (for error reporting)
            
        Returns:
            datetime: Parsed datetime object
            
        Raises:
            DataExtractionError: If datetime format is invalid
        """
        datetime_str = datetime_str.strip()
        
        try:
            return datetime.strptime(datetime_str, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            pass
        
        try:
            return datetime.strptime(datetime_str, '%Y/%m/%d %H:%M:%S')
        except ValueError:
            pass
        
        raise DataExtractionError(
            f"Invalid datetime format in {row_identifier}: '{datetime_str}'",
            file_path=filepath,
            importer_name=self.__class__.__name__,
            details="Expected format: YYYY-MM-DD HH:MM:SS or YYYY/MM/DD HH:MM:SS"
        )
    
    def _parse_amount(self, amount_str: str, row_identifier: str, filepath: str) -> Decimal:
        """Parse amount string into Decimal, handling currency symbols.
        
        Args:
            amount_str: The amount string to parse
            row_identifier: Identifier for the row (for error reporting)
            filepath: File path (for error reporting)
            
        Returns:
            Decimal: Parsed amount as positive value
            
        Raises:
            DataExtractionError: If amount format is invalid
        """
        cleaned_amount = amount_str.strip()
        cleaned_amount = cleaned_amount.replace('¥', '').replace('￥', '')
        cleaned_amount = cleaned_amount.replace(',', '').replace('，', '').strip()
        
        try:
            return abs(Decimal(cleaned_amount))
        except (ValueError, TypeError) as e:
            raise DataExtractionError(
                f"Invalid amount format in {row_identifier}: '{amount_str}'",
                file_path=filepath,
                importer_name=self.__class__.__name__,
                details=f"Amount parsing error: {str(e)}"
            )
    
    def _categorize_transaction(self, transaction_direction: str, transaction_type: str, 
                              counterparty: str, product_desc: str) -> str:
        """Return the account paired with the WeChat wallet.

        Income and neutral rows use this account as the source. Expense rows use it
        as the destination. The factory credits the source and debits the destination.

        Args:
            transaction_direction: 收入/支出 etc.
            transaction_type: Type of transaction
            counterparty: Transaction counterparty
            product_desc: Product description

        Returns:
            str: The non-wallet account for this row
        """
        if transaction_direction == '收入':
            if transaction_type == '微信红包':
                return "Income:RedPacket"
            else:
                return "Income:WeChat"
        elif transaction_direction == '中性交易':
            return "Equity:WeChat"
        elif transaction_direction == '支出':
            if transaction_type == '商户消费':
                if any(keyword in counterparty for keyword in ['滴滴', '出行']):
                    return "Expenses:Transportation"
                elif any(keyword in counterparty for keyword in ['地铁', '公交']):
                    return "Expenses:Transportation"
                elif any(keyword in product_desc for keyword in ['餐', '食', '饭']):
                    return "Expenses:Food"
                else:
                    return "Expenses:Shopping"
            else:
                return "Expenses:Unknown"
        
        return "Expenses:Unknown"
    
    def _process_transaction_row(self, row_data: dict, row_identifier: str, filepath: str) -> TransactionData:
        """Process a single transaction row into a TransactionData object.
        
        Args:
            row_data: Dictionary containing transaction data
            row_identifier: Identifier for the row (for error reporting)
            filepath: Source file path
            
        Returns:
            TransactionData: Processed transaction data
            
        Raises:
            DataExtractionError: If row data is invalid
        """
        datetime_str = row_data.get('交易时间', '').strip()
        transaction_datetime = self._parse_transaction_date(datetime_str, row_identifier, filepath)
        transaction_date = transaction_datetime.date()
        
        counterparty = row_data.get('交易对方', '').strip()
        if not counterparty:
            counterparty = "Unknown Counterparty"
        
        product_desc = row_data.get('商品', '').strip()
        transaction_type = row_data.get('交易类型', '').strip()
        
        narration_parts = []
        if transaction_type:
            narration_parts.append(f"[{transaction_type}]")
        if product_desc and product_desc != '/':
            narration_parts.append(product_desc)
        
        narration = " - ".join(narration_parts) if narration_parts else counterparty
        
        amount_str = row_data.get('金额(元)', '').strip()
        final_amount = self._parse_amount(amount_str, row_identifier, filepath)
        
        transaction_direction = row_data.get('收/支', '').strip()
        
        filtered_row = {
            str(k).strip(): str(v).strip() 
            for k, v in row_data.items() 
            if k is not None and str(k).strip() and str(v).strip()
        }
        
        metadata = {
            'original_row': filtered_row,
            'importer': self.__class__.__name__,
            'source_file': filepath,
            'row_identifier': row_identifier,
            'transaction_direction': transaction_direction,
            'transaction_type': transaction_type,
            'transaction_status': row_data.get('当前状态', '').strip(),
            'payment_method': row_data.get('支付方式', '').strip(),
            'transaction_id': row_data.get('交易单号', '').strip(),
            'merchant_id': row_data.get('商户单号', '').strip(),
            'remarks': row_data.get('备注', '').strip()
        }
        
        transaction_data = TransactionData(
            date=transaction_date,
            payee=counterparty,
            narration=narration,
            amount=final_amount,
            currency='CNY',
            metadata=metadata
        )
        
        assert transaction_data.metadata is not None
        counter_account = self._categorize_transaction(
            transaction_direction, transaction_type, counterparty, product_desc
        )
        if transaction_direction in ('收入', '中性交易'):
            transaction_data.metadata['source_account'] = counter_account
            transaction_data.metadata['destination_account'] = self.default_account
        else:
            transaction_data.metadata['source_account'] = self.default_account
            transaction_data.metadata['destination_account'] = counter_account
        
        return transaction_data

    def extract(self, filepath: str) -> List[TransactionData]:
        """Extract transactions from WeChat files (Excel or CSV) as TransactionData objects.
        
        This method parses WeChat files and converts each transaction row
        into a TransactionData object, handling the complex multi-section format.
        
        Args:
            filepath: String path to the file to extract from
            
        Returns:
            List[TransactionData]: List of TransactionData objects
            
        Raises:
            DataExtractionError: If the file cannot be parsed or contains invalid data
        """
        try:
            file_path = Path(filepath)
            logger.info(f"Starting TransactionData extraction from {file_path.name}")
            
            if file_path.suffix.lower() == '.xlsx':
                return self._extract_excel(filepath)
            elif file_path.suffix.lower() == '.csv':
                return self._extract_csv(filepath)
            else:
                raise DataExtractionError(
                    f"Unsupported file format: {file_path.suffix}",
                    file_path=filepath,
                    importer_name=self.__class__.__name__,
                    details="WeChat importer supports .xlsx and .csv files"
                )
            
        except DataExtractionError:
            raise
        except Exception as e:
            raise DataExtractionError(
                f"Unexpected error during TransactionData extraction",
                file_path=filepath,
                importer_name=self.__class__.__name__,
                details=str(e)
            ) from e
    
    def _extract_csv(self, filepath: str) -> List[TransactionData]:
        """Extract transactions from CSV WeChat files."""
        try:
            transactions = []
            file_path = Path(filepath)
            
            encoding = detect_file_encoding(filepath, self.__class__.__name__)
            logger.debug(f"Using encoding {encoding} for extraction from {file_path.name}")
            
            data_start_line = self._find_csv_data_start_line(filepath, encoding)
            if data_start_line is None:
                raise DataExtractionError(
                    "Could not find CSV data section in WeChat file",
                    file_path=filepath,
                    importer_name=self.__class__.__name__,
                    details="File appears to be missing the transaction data section"
                )
            
            with open(filepath, 'r', encoding=encoding, errors='strict') as f:
                for _ in range(data_start_line - 1):
                    next(f, None)
                
                reader = csv.DictReader(f)
                
                if reader.fieldnames:
                    reader.fieldnames = [name.strip() for name in reader.fieldnames if name.strip()]
                
                if not self.EXPECTED_HEADERS.issubset(set(reader.fieldnames or [])):
                    missing_headers = self.EXPECTED_HEADERS - set(reader.fieldnames or [])
                    raise DataExtractionError(
                        f"Missing required columns in CSV file: {missing_headers}",
                        file_path=filepath,
                        importer_name=self.__class__.__name__,
                        details=f"Expected headers: {self.EXPECTED_HEADERS}, Found: {set(reader.fieldnames or [])}"
                    )
                
                for row_index, row in enumerate(reader, start=data_start_line + 1):
                    try:
                        if not row.get('交易时间', '').strip() or not row.get('金额(元)', '').strip():
                            logger.debug(f"Row {row_index}: Skipping row with missing essential data")
                            continue
                        
                        normalized_row = {k: str(v) for k, v in row.items()}
                        
                        transaction_data = self._process_transaction_row(
                            normalized_row, f"row {row_index}", filepath
                        )
                        
                        transactions.append(transaction_data)
                        
                    except DataExtractionError:
                        raise
                    except Exception as e:
                        raise DataExtractionError(
                            f"Error processing row {row_index}",
                            file_path=filepath,
                            importer_name=self.__class__.__name__,
                            details=f"Row data: {dict(row)}\nError: {str(e)}"
                        ) from e
            
            logger.info(f"Successfully extracted {len(transactions)} TransactionData objects from {file_path.name}")
            return transactions
            
        except DataExtractionError:
            raise
        except UnicodeDecodeError as e:
            raise DataExtractionError(
                "File encoding error - unable to read Chinese characters",
                file_path=filepath,
                importer_name=self.__class__.__name__,
                details=f"Encoding error during extraction: {str(e)}"
            ) from e
        except FileNotFoundError:
            raise DataExtractionError(
                f"File not found: {filepath}",
                file_path=filepath,
                importer_name=self.__class__.__name__
            )
        except PermissionError:
            raise DataExtractionError(
                f"Permission denied reading file: {filepath}",
                file_path=filepath,
                importer_name=self.__class__.__name__
            )
        except Exception as e:
            raise DataExtractionError(
                f"Unexpected error during CSV TransactionData extraction",
                file_path=filepath,
                importer_name=self.__class__.__name__,
                details=str(e)
            ) from e
    
    def _extract_excel(self, filepath: str) -> List[TransactionData]:
        """Extract transactions from Excel WeChat files."""
        try:
            transactions = []
            file_path = Path(filepath)
            
            logger.info(f"Starting TransactionData extraction from {file_path.name}")
            
            try:
                workbook = openpyxl.load_workbook(filepath)
                worksheet = workbook.active
            except DataExtractionError:
                raise
            except Exception as e:
                raise DataExtractionError(
                    f"Could not open Excel file: {str(e)}",
                    file_path=filepath,
                    importer_name=self.__class__.__name__
                ) from e
            
            data_start_row = self._find_data_start_row(worksheet)
            if data_start_row is None:
                raise DataExtractionError(
                    "Could not find Excel data section in WeChat file",
                    file_path=filepath,
                    importer_name=self.__class__.__name__,
                    details="File appears to be missing the transaction data section"
                )
            
            headers = []
            if worksheet is not None:
                for col_num in range(1, worksheet.max_column + 1):
                    cell_value = worksheet.cell(row=data_start_row, column=col_num).value
                    if cell_value:
                        headers.append(str(cell_value).strip())
                    else:
                        headers.append('')
            
            header_indices = {header: idx for idx, header in enumerate(headers) if header}
            
            missing_headers = self.EXPECTED_HEADERS - set(header_indices.keys())
            if missing_headers:
                raise DataExtractionError(
                    f"Missing required columns in Excel file: {missing_headers}",
                    file_path=filepath,
                    importer_name=self.__class__.__name__,
                    details=f"Expected headers: {self.EXPECTED_HEADERS}, Found: {set(header_indices.keys())}"
                )
            
            if worksheet is not None:
                for row_num in range(data_start_row + 1, worksheet.max_row + 1):
                    row_data = {}  # Initialize to empty dict to avoid unbound variable
                    try:
                        for header, col_idx in header_indices.items():
                            if col_idx < len(headers):
                                cell_value = worksheet.cell(row=row_num, column=col_idx + 1).value
                                row_data[header] = str(cell_value).strip() if cell_value is not None else ''
                        
                        if not row_data.get('交易时间', '').strip() or not row_data.get('金额(元)', '').strip():
                            logger.debug(f"Row {row_num}: Skipping row with missing essential data")
                            continue
                        
                        transaction_data = self._process_transaction_row(
                            row_data, f"row {row_num}", filepath
                        )
                        
                        transactions.append(transaction_data)
                        
                    except DataExtractionError:
                        raise
                    except Exception as e:
                        raise DataExtractionError(
                            f"Error processing row {row_num}",
                            file_path=filepath,
                            importer_name=self.__class__.__name__,
                            details=f"Row data: {row_data}\nError: {str(e)}"
                        ) from e
            
            logger.info(f"Successfully extracted {len(transactions)} TransactionData objects from {file_path.name}")
            return transactions
            
        except DataExtractionError:
            raise
        except FileNotFoundError:
            raise DataExtractionError(
                f"File not found: {filepath}",
                file_path=filepath,
                importer_name=self.__class__.__name__
            )
        except PermissionError:
            raise DataExtractionError(
                f"Permission denied reading file: {filepath}",
                file_path=filepath,
                importer_name=self.__class__.__name__
            )
        except Exception as e:
            raise DataExtractionError(
                f"Unexpected error during TransactionData extraction",
                file_path=filepath,
                importer_name=self.__class__.__name__,
                details=str(e)
            ) from e
    
    @property
    def name(self) -> str:
        """Human-readable name for this importer."""
        if self.metadata:
            return self.metadata.name
        return "WeChat Importer"
