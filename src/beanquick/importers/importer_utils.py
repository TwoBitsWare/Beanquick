"""
Utility functions for working with importers.

This module provides utility functions for importer identification and management,
supporting the rule persistence system by providing consistent importer ID generation.
"""

import re
import chardet
from pathlib import Path
from typing import TYPE_CHECKING

from .core.exceptions import DataExtractionError

if TYPE_CHECKING:
    from .core.abc import BeanquickImporter

# Maximum number of bytes to read for encoding detection
HEAD_DETECT_MAX_BYTES = 128 * 1024


def get_importer_id(importer: "BeanquickImporter") -> str:
    """Extract importer identifier from BeanquickImporter instance.
    
    This function generates a consistent identifier for importers by transforming
    the class name of the importer. The transformation follows these rules:
    
    1. Take the class name of the importer
    2. Convert CamelCase to snake_case
    3. Convert to lowercase
    4. Remove 'importer' suffix if present
    5. Remove 'csv' suffix if present
    
    Examples:
        CMBCreditCardCSVImporter -> "cmb_credit_card"
        AlipayImporter -> "alipay"
        BankOfAmericaCSVImporter -> "bank_of_america"
        SimpleImporter -> "simple"
    
    Args:
        importer: BeanquickImporter instance
        
    Returns:
        str: Consistent identifier for the importer
        
    Raises:
        TypeError: If the importer doesn't have a __class__ attribute
    """
    if not hasattr(importer, '__class__'):
        raise TypeError("importer must have a __class__ attribute")
    
    # Get the class name
    class_name = importer.__class__.__name__
    
    # Convert CamelCase to snake_case
    # First, handle sequences of uppercase letters followed by lowercase (e.g., "HSBCUKImporter" -> "HSBCUK_Importer")
    name = re.sub('([A-Z]+)([A-Z][a-z])', r'\1_\2', class_name)
    # Then handle lowercase/digit followed by uppercase (e.g., "word1Word" -> "word1_Word")
    name = re.sub('([a-z\\d])([A-Z])', r'\1_\2', name)
    # Convert to lowercase
    name = name.lower()
    
    # Remove common suffixes
    name = name.replace('_importer', '').replace('_csv', '')
    name = name.replace('importer', '').replace('csv', '')
    
    # Clean up any double underscores or leading/trailing underscores
    name = re.sub('_+', '_', name).strip('_')
    
    # Ensure we have a non-empty result
    if not name:
        # Fallback to original class name if transformation results in empty string
        name = class_name.lower()
    
    return name


def detect_file_encoding(filepath: str, importer_name: str = "Unknown") -> str:
    """Detect the encoding of a file using chardet with robust validation.
    
    This function attempts to detect the file encoding automatically, with
    special handling for Chinese encodings commonly used in financial files.
    It validates the detected encoding by trying to read the entire file.
    
    Args:
        filepath: String path to the file to analyze
        importer_name: Name of the importer for error reporting
        
    Returns:
        str: The detected encoding name
        
    Raises:
        DataExtractionError: If encoding cannot be determined
    """
    try:
        # Read a sample of the file for encoding detection
        with open(filepath, 'rb') as f:
            raw_data = f.read(HEAD_DETECT_MAX_BYTES)
            
        if not raw_data:
            raise DataExtractionError(
                "File is empty",
                file_path=filepath,
                importer_name=importer_name
            )
        
        # Use chardet for automatic detection
        detection_result = chardet.detect(raw_data)
        detected_encoding = detection_result.get('encoding')
        confidence = detection_result.get('confidence', 0)
        
        # Always try to validate encodings by attempting to read the entire file
        # Priority order: chardet result first, then fallbacks
        encodings_to_try = []
        if detected_encoding:
            encodings_to_try.append(detected_encoding)
        
        # Add common Chinese encodings as fallbacks
        fallback_encodings = ['gbk', 'gb2312', 'gb18030', 'utf-8', 'utf-8-sig']
        for enc in fallback_encodings:
            if enc not in encodings_to_try:
                encodings_to_try.append(enc)
        
        # Try each encoding and validate by reading the entire file
        for encoding in encodings_to_try:
            try:
                # Test if we can read the entire file with this encoding
                with open(filepath, 'r', encoding=encoding) as f:
                    # Read the entire file to validate encoding works throughout
                    f.read()
                return encoding
            except UnicodeDecodeError:
                continue
            except Exception:
                continue
        
        # If all encodings fail, raise detailed error
        raise DataExtractionError(
            "Could not determine file encoding",
            file_path=filepath,
            importer_name=importer_name,
            details=f"Chardet detected: {detected_encoding} (confidence: {confidence:.2f}), "
                   f"tried encodings: {encodings_to_try}"
        )
        
    except FileNotFoundError:
        raise DataExtractionError(
            f"File not found: {filepath}",
            file_path=filepath,
            importer_name=importer_name
        )
    except PermissionError:
        raise DataExtractionError(
            f"Permission denied reading file: {filepath}",
            file_path=filepath,
            importer_name=importer_name
        )
    except Exception as e:
        raise DataExtractionError(
            f"Error detecting file encoding: {str(e)}",
            file_path=filepath,
            importer_name=importer_name
        ) from e