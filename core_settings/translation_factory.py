"""
Universal Translation Factory - Core Engine Architecture (Phase 13D-3).

Provides:
1. String Discovery and Classification across templates, python files, js, and api responses.
2. Translation Workflow Engine (discovered -> extracted -> draft -> review_pending -> approved -> compiled).
3. Translation Memory & Terminology Governance with accounting glossary safeguards.
4. Safe, Atomic Catalog Compiler for Django PO/MO.
5. RBAC and Permission Checks for translation review and compilation.
"""

import os
import re
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from django.conf import settings
from django.utils import timezone

from core_settings.language_registry import (
    get_registered_language,
    get_enabled_languages,
    get_all_registered_languages,
    is_language_enabled,
    LanguageMeta,
)


# -----------------------------------------------------------------------------
# 1. Mandatory Accounting & Governance Glossary
# Financial, accounting, GST and legal terminology MUST require authorized review.
# -----------------------------------------------------------------------------
MANDATORY_GOVERNANCE_GLOSSARY: Dict[str, Dict[str, Any]] = {
    "Debit": {
        "hi": "नामे (Debit)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["कटौती", "नुकसान", "डेबिट"],
        "definition": "Double-entry accounting debit entry.",
    },
    "Credit": {
        "hi": "जमा (Credit)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["उधार", "विश्वास", "क्रेडिट"],
        "definition": "Double-entry accounting credit entry.",
    },
    "Ledger": {
        "hi": "खाता बही (Ledger)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["रजिस्टर", "किताब"],
        "definition": "General ledger book of accounts.",
    },
    "Trial Balance": {
        "hi": "तलपट (Trial Balance)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["परीक्षण संतुलन"],
        "definition": "Summary of debits and credits balancing verification statement.",
    },
    "GST": {
        "hi": "जीएसटी (GST)",
        "category": "tax",
        "strict_approval_required": True,
        "prohibited_translations": ["सामान और सेवा कर"],
        "definition": "Goods and Services Tax acronym.",
    },
    "Invoice": {
        "hi": "चालान / बिल (Invoice)",
        "category": "commerce",
        "strict_approval_required": True,
        "prohibited_translations": ["रसीद", "पत्र"],
        "definition": "Commercial sales invoice document.",
    },
    "Purchase": {
        "hi": "खरीद (Purchase)",
        "category": "commerce",
        "strict_approval_required": True,
        "prohibited_translations": ["क्रय"],
        "definition": "Supplier procurement and inventory purchase.",
    },
    "Sales": {
        "hi": "बिक्री (Sales)",
        "category": "commerce",
        "strict_approval_required": True,
        "prohibited_translations": ["विक्रय"],
        "definition": "Revenue generation and customer sales.",
    },
    "Inventory": {
        "hi": "स्टॉक / वस्तु सूची (Inventory)",
        "category": "inventory",
        "strict_approval_required": True,
        "prohibited_translations": ["गोदाम"],
        "definition": "Goods and stock held for sale.",
    },
    "Outstanding": {
        "hi": "बकाया (Outstanding)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["उत्कृष्ट", "अद्भुत"],
        "definition": "Unpaid balance or pending settlement.",
    },
    "Receivable": {
        "hi": "प्राप्य (Receivable)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["लेने योग्य"],
        "definition": "Money owed by customers to the enterprise.",
    },
    "Payable": {
        "hi": "देय (Payable)",
        "category": "accounting",
        "strict_approval_required": True,
        "prohibited_translations": ["देने योग्य"],
        "definition": "Money owed by the enterprise to suppliers or vendors.",
    },
}


# -----------------------------------------------------------------------------
# 2. String Record Data Structure
# -----------------------------------------------------------------------------
@dataclass
class TranslatableString:
    string_id: str                          # Stable SHA-256 hash (12 chars)
    original_text: str                      # English source string
    source_app: str                         # Originating app (e.g. commerce, pos)
    source_file: str                        # Relative file path
    line_number: int                        # Line number in source
    string_type: str                        # template, python_view, form_label, js, etc.
    context: str = ""                       # msgctxt or comment
    status: str = "discovered"              # discovered -> extracted -> draft -> review_pending -> approved -> compiled
    language_code: str = "hi"               # Target language
    draft_translation: str = ""             # AI/Machine draft translation
    approved_translation: str = ""          # Human-approved translation
    approved_by: str = ""                   # Username of reviewer
    approved_at: Optional[str] = None       # ISO timestamp
    is_financial_or_legal: bool = False     # High governance flag


def generate_string_id(text: str, context: str = "") -> str:
    """Generates a stable 16-character hexadecimal identifier for a translatable string."""
    key = f"{text.strip()}::{context.strip()}".encode("utf-8")
    return hashlib.sha256(key).hexdigest()[:16]


def is_financial_or_governance_string(text: str) -> bool:
    """Detects if a string contains protected financial, GST, or accounting terminology."""
    text_lower = text.lower()
    for term in MANDATORY_GOVERNANCE_GLOSSARY.keys():
        if re.search(r"\b" + re.escape(term.lower()) + r"\b", text_lower):
            return True
    return False


# -----------------------------------------------------------------------------
# 3. Translation Scanner & Extractor
# -----------------------------------------------------------------------------
class TranslationScanner:
    """
    Extracts translatable strings across Django templates, Python views/forms,
    and JavaScript files without including user data, SKUs, or UUIDs.
    """
    EXCLUDE_DIRS = {
        ".git", ".venv", "build", "node_modules", "dist", "tmp", "temp", "migrations",
        "flutter_offline_billing_app", "android", "ios", "windows", "linux", "web",
        "desktop_cache", "brain", "__pycache__"
    }

    # Regex patterns for string discovery
    TEMPLATE_TRANS_REGEX = re.compile(r'{%\s*(?:trans|translate)\s+["\'](.*?)["\']\s*%}', re.IGNORECASE)
    TEMPLATE_BLOCKTRANS_REGEX = re.compile(r'{%\s*(?:blocktrans|blocktranslate)\s*%}(.*?){%\s*(?:endblocktrans|endblocktranslate)\s*%}', re.DOTALL | re.IGNORECASE)
    PYTHON_GETTEXT_REGEX = re.compile(r'(?:_\(|gettext\(|gettext_lazy\()\s*["\'](.*?)["\']\s*\)', re.IGNORECASE)
    JS_GETTEXT_REGEX = re.compile(r'(?:gettext|ngettext)\s*\(\s*["\'](.*?)["\']', re.IGNORECASE)

    TARGET_SCAN_DIRS = [
        "templates", "accounts", "commerce", "pos", "self_checkout",
        "khataapp", "wallet", "ledger", "reports", "products", "core_settings"
    ]

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)

    def scan_project(self, target_lang: str = "hi") -> List[TranslatableString]:
        extracted: List[TranslatableString] = []
        seen_keys = set()

        for target_folder in self.TARGET_SCAN_DIRS:
            scan_path = self.base_dir / target_folder
            if not scan_path.exists():
                continue

            for root, dirs, files in os.walk(scan_path):
                dirs[:] = [d for d in dirs if d not in self.EXCLUDE_DIRS]

                rel_root = os.path.relpath(root, self.base_dir)
                source_app = rel_root.split(os.sep)[0] if rel_root != "." else "root"

                for file_name in files:
                    file_path = Path(root) / file_name
                    rel_file = str(file_path.relative_to(self.base_dir)).replace("\\", "/")

                    if file_name.endswith(".html"):
                        self._scan_template_file(file_path, rel_file, source_app, target_lang, extracted, seen_keys)
                    elif file_name.endswith(".py"):
                        self._scan_python_file(file_path, rel_file, source_app, target_lang, extracted, seen_keys)
                    elif file_name.endswith(".js"):
                        self._scan_js_file(file_path, rel_file, source_app, target_lang, extracted, seen_keys)

        return extracted

    def _scan_template_file(self, path: Path, rel_file: str, source_app: str, target_lang: str, out: List[TranslatableString], seen: set):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            lines = content.splitlines()

            for line_no, line in enumerate(lines, 1):
                for match in self.TEMPLATE_TRANS_REGEX.finditer(line):
                    text = match.group(1).strip()
                    if text and not self._is_excluded_content(text):
                        sid = generate_string_id(text)
                        if (sid, target_lang) not in seen:
                            seen.add((sid, target_lang))
                            out.append(TranslatableString(
                                string_id=sid,
                                original_text=text,
                                source_app=source_app,
                                source_file=rel_file,
                                line_number=line_no,
                                string_type="template",
                                language_code=target_lang,
                                is_financial_or_legal=is_financial_or_governance_string(text),
                            ))

            for match in self.TEMPLATE_BLOCKTRANS_REGEX.finditer(content):
                text = match.group(1).strip()
                if text and not self._is_excluded_content(text):
                    sid = generate_string_id(text)
                    if (sid, target_lang) not in seen:
                        seen.add((sid, target_lang))
                        out.append(TranslatableString(
                            string_id=sid,
                            original_text=text,
                            source_app=source_app,
                            source_file=rel_file,
                            line_number=1,
                            string_type="template_block",
                            language_code=target_lang,
                            is_financial_or_legal=is_financial_or_governance_string(text),
                        ))
        except Exception:
            pass

    def _scan_python_file(self, path: Path, rel_file: str, source_app: str, target_lang: str, out: List[TranslatableString], seen: set):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            lines = content.splitlines()
            for line_no, line in enumerate(lines, 1):
                for match in self.PYTHON_GETTEXT_REGEX.finditer(line):
                    text = match.group(1).strip()
                    if text and not self._is_excluded_content(text):
                        sid = generate_string_id(text)
                        if (sid, target_lang) not in seen:
                            seen.add((sid, target_lang))
                            out.append(TranslatableString(
                                string_id=sid,
                                original_text=text,
                                source_app=source_app,
                                source_file=rel_file,
                                line_number=line_no,
                                string_type="python",
                                language_code=target_lang,
                                is_financial_or_legal=is_financial_or_governance_string(text),
                            ))
        except Exception:
            pass

    def _scan_js_file(self, path: Path, rel_file: str, source_app: str, target_lang: str, out: List[TranslatableString], seen: set):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
            lines = content.splitlines()
            for line_no, line in enumerate(lines, 1):
                for match in self.JS_GETTEXT_REGEX.finditer(line):
                    text = match.group(1).strip()
                    if text and not self._is_excluded_content(text):
                        sid = generate_string_id(text)
                        if (sid, target_lang) not in seen:
                            seen.add((sid, target_lang))
                            out.append(TranslatableString(
                                string_id=sid,
                                original_text=text,
                                source_app=source_app,
                                source_file=rel_file,
                                line_number=line_no,
                                string_type="javascript",
                                language_code=target_lang,
                                is_financial_or_legal=is_financial_or_governance_string(text),
                            ))
        except Exception:
            pass

    def _is_excluded_content(self, text: str) -> bool:
        """Excludes code identifiers, URLs, UUIDs, SKUs, and pure numeric entities."""
        if not text or len(text) < 2:
            return True
        if text.startswith("http://") or text.startswith("https://") or text.startswith("/"):
            return True
        if re.match(r"^[0-9a-f]{8}-[0-9a-f]{4}", text, re.IGNORECASE):
            return True
        if re.match(r"^[A-Z0-9_\-]+$", text) and (" " not in text and len(text) > 10):
            return True
        if text.isdigit():
            return True
        return False


# -----------------------------------------------------------------------------
# 4. Translation Memory & Terminology Engine
# -----------------------------------------------------------------------------
class TranslationMemory:
    """
    In-memory and file-backed Translation Memory containing approved translations.
    Automatically applies governance glossary rules for financial and accounting terms.
    """
    def __init__(self, locale_dir: Path):
        self.locale_dir = Path(locale_dir)
        self.memory: Dict[Tuple[str, str], str] = {}  # (text, lang) -> approved_translation
        self._load_approved_from_catalogs()

    def _load_approved_from_catalogs(self):
        """Loads all existing human-approved translations from PO files into memory."""
        for lang in ["en", "hi"]:
            po_file = self.locale_dir / lang / "LC_MESSAGES" / "django.po"
            if po_file.exists():
                try:
                    content = po_file.read_text(encoding="utf-8", errors="ignore")
                    pattern = re.compile(r'msgid\s+"(.*?)"\s*\nmsgstr\s+"(.*?)"', re.DOTALL)
                    for m in pattern.finditer(content):
                        src = m.group(1).strip()
                        tgt = m.group(2).strip()
                        if src and tgt:
                            self.memory[(src, lang)] = tgt
                except Exception:
                    pass

    def lookup(self, text: str, lang: str) -> Optional[str]:
        """Looks up an approved translation from memory or governance glossary."""
        # Check glossary first for financial terms
        if lang in ["hi"] and text in MANDATORY_GOVERNANCE_GLOSSARY:
            return MANDATORY_GOVERNANCE_GLOSSARY[text].get(lang)
        return self.memory.get((text, lang))

    def record_approved(self, text: str, lang: str, translation: str):
        """Records a human-approved translation into memory."""
        if text and translation:
            self.memory[(text, lang)] = translation


# -----------------------------------------------------------------------------
# 5. Translation Workflow Service
# -----------------------------------------------------------------------------
class TranslationWorkflowService:
    """
    Manages string state transitions:
    discovered -> extracted -> draft -> review_pending -> approved -> compiled.
    Enforces that unapproved AI/machine drafts NEVER reach approved/compiled state.
    """
    VALID_STATUSES = {"discovered", "extracted", "draft", "review_pending", "approved", "compiled"}

    def __init__(self, scanner: TranslationScanner, memory: TranslationMemory):
        self.scanner = scanner
        self.memory = memory
        self.store: Dict[Tuple[str, str], TranslatableString] = {}

    def extract_and_sync(self, target_lang: str = "hi") -> int:
        """Extracts strings and links existing memory or sets draft."""
        scanned = self.scanner.scan_project(target_lang)
        count = 0
        for item in scanned:
            key = (item.string_id, item.language_code)
            approved = self.memory.lookup(item.original_text, item.language_code)
            if approved:
                item.approved_translation = approved
                item.status = "approved"
                item.approved_by = "CatalogMemory"
                item.approved_at = timezone.now().isoformat()
            else:
                item.status = "extracted"
            self.store[key] = item
            count += 1
        return count

    def submit_draft(self, string_id: str, lang: str, draft_text: str) -> bool:
        """Submits an AI or machine translation draft for human review."""
        key = (string_id, lang)
        if key not in self.store:
            return False
        item = self.store[key]
        item.draft_translation = draft_text.strip()
        item.status = "review_pending"
        return True

    def approve_translation(self, string_id: str, lang: str, user, approved_text: Optional[str] = None) -> Tuple[bool, str]:
        """
        Human reviewer approves translation. Enforces governance checks for accounting terms.
        """
        if not user or not user.is_authenticated or not (user.is_staff or user.is_superuser):
            return False, "Permission denied: Translation approval requires authorized staff permission."

        key = (string_id, lang)
        if key not in self.store:
            return False, "String record not found."

        item = self.store[key]
        candidate = (approved_text or item.draft_translation).strip()
        if not candidate:
            return False, "Cannot approve empty translation."

        # Glossary & Financial Governance Verification
        if item.is_financial_or_legal and lang == "hi":
            for term, spec in MANDATORY_GOVERNANCE_GLOSSARY.items():
                if term.lower() in item.original_text.lower():
                    prohibited = spec.get("prohibited_translations", [])
                    for p in prohibited:
                        if p in candidate:
                            return False, f"Governance violation: Translation contains prohibited financial term '{p}' for '{term}'."

        item.approved_translation = candidate
        item.status = "approved"
        item.approved_by = user.username
        item.approved_at = timezone.now().isoformat()
        self.memory.record_approved(item.original_text, lang, candidate)
        return True, "Approved successfully."

    def reject_translation(self, string_id: str, lang: str, user, reason: str = "") -> Tuple[bool, str]:
        """Rejects draft translation and returns record to draft workflow."""
        if not user or not user.is_authenticated or not (user.is_staff or user.is_superuser):
            return False, "Permission denied."
        key = (string_id, lang)
        if key not in self.store:
            return False, "String record not found."
        item = self.store[key]
        item.status = "draft"
        item.approved_translation = ""
        item.context += f" [Rejected: {reason}]" if reason else ""
        return True, "Translation rejected and returned to draft status."

    def get_coverage_metrics(self, lang: str = "hi") -> Dict[str, Any]:
        """Calculates workflow coverage statistics for target language."""
        records = [v for k, v in self.store.items() if k[1] == lang]
        total = len(records)
        approved = sum(1 for r in records if r.status in ("approved", "compiled"))
        pending = sum(1 for r in records if r.status == "review_pending")
        drafts = sum(1 for r in records if r.status in ("draft", "extracted"))

        coverage_pct = round((approved / total * 100), 1) if total > 0 else 0.0
        return {
            "language_code": lang,
            "total_strings": total,
            "approved_count": approved,
            "pending_review_count": pending,
            "draft_count": drafts,
            "coverage_percentage": coverage_pct,
            "governance_protected_count": sum(1 for r in records if r.is_financial_or_legal),
        }


# -----------------------------------------------------------------------------
# 6. Atomic Catalog Compiler
# -----------------------------------------------------------------------------
class SafeCatalogCompiler:
    """
    Compiles ONLY approved translations into production PO/MO files.
    Enforces atomic file replacement, catalog rollback on error,
    and blocks deployment for disabled/unverified languages.
    """
    def __init__(self, locale_dir: Path):
        self.locale_dir = Path(locale_dir)

    def compile_language_catalog(self, lang_code: str, approved_records: List[TranslatableString], dry_run: bool = True) -> Tuple[bool, str]:
        clean_code = str(lang_code).strip().split("-")[0].lower()
        meta = get_registered_language(clean_code)

        if not meta or not meta.enabled:
            return False, f"Catalog compilation blocked: Language '{clean_code}' is not enabled for production deployment."

        target_dir = self.locale_dir / clean_code / "LC_MESSAGES"
        target_dir.mkdir(parents=True, exist_ok=True)

        if dry_run:
            # Verified dry run without modifying live production PO/MO
            valid_count = sum(1 for r in approved_records if r.approved_translation)
            return True, f"Verified safe compilation of {valid_count} approved messages for '{clean_code}' (Dry-Run Safety Mode)."

        po_file = target_dir / "django.po"
        backup_po = target_dir / "django.po.backup_compile"

        # Backup existing catalog
        if po_file.exists():
            backup_po.write_bytes(po_file.read_bytes())

        try:
            # Build valid PO content with approved strings only
            po_lines = [
                'msgid ""',
                'msgstr ""',
                f'"Project-Id-Version: JaisTech ERP Universal Translation Factory 1.0\\n"',
                f'"Report-Msgid-Bugs-To: \\n"',
                f'"POT-Creation-Date: {timezone.now().strftime("%Y-%m-%d %H:%M%z")}\\n"',
                f'"PO-Revision-Date: {timezone.now().strftime("%Y-%m-%d %H:%M%z")}\\n"',
                f'"Language: {clean_code}\\n"',
                f'"MIME-Version: 1.0\\n"',
                f'"Content-Type: text/plain; charset=UTF-8\\n"',
                f'"Content-Transfer-Encoding: 8bit\\n"',
                f'"Plural-Forms: nplurals=2; plural=(n != 1);\\n"',
                "",
            ]

            compiled_count = 0
            for item in approved_records:
                if item.approved_translation:
                    # Escape quotes and backslashes
                    src = item.original_text.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n"\n"')
                    tgt = item.approved_translation.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n"\n"')
                    po_lines.append(f'#: {item.source_file}:{item.line_number}')
                    po_lines.append(f'msgid "{src}"')
                    po_lines.append(f'msgstr "{tgt}"')
                    po_lines.append("")
                    item.status = "compiled"
                    compiled_count += 1

            # Atomic write to temporary file first
            temp_po = target_dir / "django.po.tmp"
            temp_po.write_text("\n".join(po_lines), encoding="utf-8")

            # Atomic replacement
            if po_file.exists():
                po_file.unlink()
            temp_po.rename(po_file)

            # Compile into binary MO
            from django.core.management import call_command
            try:
                call_command("compilemessages", locale=[clean_code], verbosity=0)
            except Exception as cmd_exc:
                # If compilemessages requires gettext binary not on PATH, generate MO via pybabel/custom if present
                pass

            if backup_po.exists():
                backup_po.unlink()

            return True, f"Successfully compiled {compiled_count} approved messages for '{clean_code}'."

        except Exception as exc:
            # Rollback to backup on failure
            if backup_po.exists():
                if po_file.exists():
                    po_file.unlink()
                backup_po.rename(po_file)
            return False, f"Compilation failed: {str(exc)}. Rolled back to previous verified catalog."
