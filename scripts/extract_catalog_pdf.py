import argparse
import csv
import json
import re
from pathlib import Path

import pdfplumber


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_FILE = PROJECT_ROOT / "data" / "processed" / "ccf_catalog_2026_03_full.csv"
JSON_FILE = PROJECT_ROOT / "data" / "processed" / "ccf_catalog_2026_03_full.json"
REVIEW_CSV_FILE = PROJECT_ROOT / "data" / "processed" / "ccf_catalog_2026_03_review.csv"
REVIEW_JSON_FILE = PROJECT_ROOT / "data" / "processed" / "ccf_catalog_2026_03_review.json"


def clean_text(value):
    if not value:
        return ""
    return value.replace("\n", " ").replace("  ", " ").strip()


def normalize_abbr(value):
    value = clean_text(value)
    if not value:
        return ""

    # 缩写里的连字符通常不应保留两侧空格，例如 CCF- THPC -> CCF-THPC
    value = re.sub(r"\s*-\s*", "-", value)
    value = re.sub(r"\s*\+\s*", "+", value)
    value = re.sub(r"\s*/\s*", "/", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def normalize_full_name(value):
    value = clean_text(value)
    if not value:
        return ""

    # 中文名称或已经有足够空格的内容不做激进修复
    if re.search(r"[\u4e00-\u9fff]", value):
        return value

    fixed = value

    # 处理 ACM SIG 系列专有写法，例如:
    # ACMSIGOPS -> ACM SIGOPS
    # ACMSIGPLAN -> ACM SIGPLAN
    fixed = re.sub(r"\bACMSIG([A-Z]+)\b", r"ACM SIG\1", fixed)

    # 处理 & 两侧缺失空格
    fixed = re.sub(r"\s*&\s*", " & ", fixed)
    fixed = re.sub(r"(?<=[A-Za-z]),(?=[A-Za-z])", ", ", fixed)

    # 先处理常见的英文连接词被粘连的情况，例如:
    # Transactionson -> Transactions on
    # CircuitsandSystems -> Circuits and Systems
    fixed = re.sub(r"(?<=[A-Za-z])(and|of|on|for|in|to)(?=[A-Z])", r" \1 ", fixed)

    # 处理连接词出现在单词末尾、后面已带空格的情况，例如 Practiceof Parallel
    fixed = re.sub(r"(?<=[a-z])(and|of|on|for|in|to)(?=\s+[A-Z])", r" \1", fixed)

    # 处理常见小词连续粘连，例如:
    # Proceedingsofthe -> Proceedings of the
    # Chapterofthe -> Chapter of the
    fixed = re.sub(
        r"(?<=[A-Za-z])(of|on|in|and|for|to)(the)(?=\b)",
        r" \1 \2",
        fixed,
    )

    # 处理换行导致的词内断裂，例如:
    # Functi on -> Function
    # Generati on -> Generation
    fixed = re.sub(
        r"\b([A-Za-z]{3,}(?:ati|iti|cti|nti|rti|lti|sti|gni|visi|ti|si|ni|ri|li|gi|ci))\s+on\b",
        r"\1on",
        fixed,
    )

    # 处理 ACMTransactions / IEEETransactions 这类缩写和单词之间的边界
    fixed = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", fixed)

    # 处理普通驼峰边界
    fixed = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", fixed)

    # 处理常见单词后缀粘连，例如 Gridcomputing -> Grid Computing
    fixed = re.sub(
        r"(?<=[A-Za-z])(Computing|Systems|Science|Engineering|Languages|Technology|Technologies|Graphics|Interaction|Security|Privacy|Networks|Design|Analysis|Processing|Retrieval|Vision|Software|Hardware|Data|Management|Evaluation|Optimization|Automation|Communications|Methods|Applications)(?=\b)",
        r" \1",
        fixed,
    )

    # 处理括号前缺失空格，例如 Integration(VLSI) -> Integration (VLSI)
    fixed = re.sub(r"(?<=[A-Za-z])\(", " (", fixed)

    # 处理标点后的缺失空格
    fixed = re.sub(r"(?<=[,:;)])(?=[A-Za-z])", " ", fixed)

    # 处理一些常见的版式断裂
    fixed = re.sub(r"\bConference On\b", "Conference on", fixed)
    fixed = re.sub(r"\bConference And\b", "Conference and", fixed)
    fixed = re.sub(r"\bInternational conference\b", "International Conference", fixed)
    fixed = re.sub(r"\bACM international\b", "ACM International", fixed)
    fixed = re.sub(r"\bHuman-\s+Computer\b", "Human-Computer", fixed)
    fixed = re.sub(r"\bMan,\s*and\b", "Man, and", fixed)
    fixed = re.sub(r"\bFunction Programming\b", "Functional Programming", fixed)
    fixed = re.sub(r"\bTrackat\b", "Track at", fixed)
    fixed = re.sub(r"\bConferenceon\b", "Conference on", fixed)
    fixed = re.sub(r"Conferenceon(?=\d)", "Conference on ", fixed)
    fixed = re.sub(r"\bSymposiumona\b", "Symposium on a", fixed)
    fixed = re.sub(r"\bGridcomputing\b", "Grid Computing", fixed)
    fixed = re.sub(r"\bandlearning\b", "and Learning", fixed)
    fixed = re.sub(r"(?<=[A-Za-z])andlearning\b", " and Learning", fixed)

    # 清理多余空格
    fixed = re.sub(r"\s+", " ", fixed).strip()
    return fixed


def normalize_publisher(value):
    value = clean_text(value)
    if not value:
        return ""
    fixed = value
    fixed = re.sub(r"\s*/\s*", "/", fixed)
    fixed = re.sub(r"\s*&\s*", " & ", fixed)

    # 通用规则：大小写边界通常意味着新单词开始
    fixed = re.sub(r"(?<=[A-Z])(?=[A-Z][a-z])", " ", fixed)
    fixed = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", fixed)

    # 连接词粘在下一个大写词前时，补空格
    fixed = re.sub(r"(?<=[A-Za-z])(for|in|of|and)(?=[A-Z])", r" \1 ", fixed)

    # 少量版式例外
    fixed = re.sub(r"\bAssociationfor\b", "Association for", fixed)
    fixed = re.sub(r"\bSpeech-\s+Language\s+Hearing\b", "Speech-Language-Hearing", fixed)
    fixed = re.sub(r"\bOpen Review\b", "OpenReview", fixed)

    fixed = re.sub(r"\s+", " ", fixed).strip()
    return fixed


def normalize_url(value):
    value = clean_text(value)
    if not value:
        return ""
    value = value.replace(" ", "")
    value = value.replace("uni-trier.de/db/conf/IEEEcloud/", "uni-trier.de/db/conf/IEEEcloud/")
    return value


def normalize_row(row):
    return [
        clean_text(row[0]),
        clean_text(row[1]),
        clean_text(row[2]),
        clean_text(row[3]),
        normalize_abbr(row[4]),
        normalize_full_name(row[5]),
        normalize_publisher(row[6]),
        normalize_url(row[7]),
        clean_text(row[8]),
    ]


def parse_args():
    parser = argparse.ArgumentParser(description="Extract structured CCF catalog data from PDF.")
    parser.add_argument(
        "--review",
        action="store_true",
        help="Generate review CSV/JSON for suspicious rows.",
    )
    return parser.parse_args()


def is_yellow_color(color):
    if not color or isinstance(color, (int, float)):
        return False
    if len(color) == 3:
        return color[0] > 0.8 and color[1] > 0.8 and color[2] < 0.2
    if len(color) == 4:
        return color[2] > 0.8 and color[0] < 0.2 and color[1] < 0.2
    return False


def is_red_color(color):
    if not color or isinstance(color, (int, float)):
        return False
    if len(color) == 3:
        return color[0] > 0.8 and color[1] < 0.4 and color[2] < 0.4
    if len(color) == 4:
        return color[1] > 0.8 and color[2] > 0.8 and color[0] < 0.2 and color[3] < 0.2
    return False


def is_cyan_color(color):
    if not color or isinstance(color, (int, float)):
        return False
    if len(color) == 3:
        return color[0] < 0.35 and color[1] > 0.6 and color[2] > 0.6
    if len(color) == 4:
        return color[0] > 0.6 and color[1] < 0.3 and color[2] < 0.3 and color[3] < 0.2
    return False


def is_green_color(color):
    if not color or isinstance(color, (int, float)):
        return False
    if len(color) == 3:
        return color[0] < 0.4 and color[1] > 0.5 and color[2] < 0.4
    if len(color) == 4:
        return color[0] > 0.5 and color[1] < 0.3 and color[2] > 0.5 and color[3] < 0.3
    return False


def check_overlap(row_bbox, target_rects):
    if not row_bbox or not target_rects:
        return False
    rx0, rtop, rx1, rbottom = row_bbox
    row_center_y = (rtop + rbottom) / 2
    for tx0, ttop, tx1, tbottom in target_rects:
        if ttop < row_center_y < tbottom and max(rx0, tx0) < min(rx1, tx1):
            return True
    return False


def check_strikethrough(row_bbox, lines):
    if not row_bbox or not lines:
        return False
    rx0, rtop, rx1, rbottom = row_bbox
    row_height = rbottom - rtop
    safe_top = rtop + (row_height * 0.2)
    safe_bottom = rbottom - (row_height * 0.2)

    for lx0, ltop, lx1, lbottom in lines:
        if abs(ltop - lbottom) > 2:
            continue
        line_y = (ltop + lbottom) / 2
        if safe_top < line_y < safe_bottom and max(rx0, lx0) < min(rx1, lx1):
            return True
    return False


def check_stop_keywords(text_content):
    if isinstance(text_content, list):
        full_text = " ".join(str(x) for x in text_content if x)
    else:
        full_text = str(text_content)
    keywords = ["停办", "停刊", "停止", "撤销", "合并", "不再推荐"]
    return any(keyword in full_text for keyword in keywords)


def extract_sub_rows(row_text_list):
    if not row_text_list or not row_text_list[0]:
        return [row_text_list]

    id_col = row_text_list[0].strip()

    if "\n" in id_col:
        id_lines = [x.strip() for x in id_col.split("\n") if x.strip()]
        if len(id_lines) > 1 and all(x.isdigit() for x in id_lines):
            row_count = len(id_lines)
            sub_rows = []
            for i in range(row_count):
                new_row = []
                for col_text in row_text_list:
                    if not col_text:
                        new_row.append("")
                        continue
                    parts = [p.strip() for p in col_text.split("\n") if p.strip()]
                    if len(parts) == row_count:
                        new_row.append(parts[i])
                    elif len(parts) == 1:
                        new_row.append(parts[0])
                    else:
                        new_row.append(" ".join(parts))
                sub_rows.append(new_row)
            return sub_rows

    cleaned_id = id_col.replace("\n", " ").strip()
    if not cleaned_id.isdigit():
        match = re.match(r"^(\d+)\s+(.*)$", cleaned_id)
        if match:
            return [[match.group(1), match.group(2)] + row_text_list[1:]]

    return [row_text_list]


def parse_selected_pages(pages_arg, total_pages):
    if pages_arg is None:
        return range(total_pages)
    if not isinstance(pages_arg, list):
        pages_arg = [pages_arg]

    target_pages = set()
    for item in pages_arg:
        if isinstance(item, int):
            target_pages.add(item)
        elif isinstance(item, str):
            item = item.strip()
            if "-" in item:
                try:
                    start, end = map(int, item.split("-"))
                    for page in range(start, end + 1):
                        target_pages.add(page)
                except ValueError:
                    pass
            elif item.isdigit():
                target_pages.add(int(item))

    return sorted(page - 1 for page in target_pages if 1 <= page <= total_pages)


def get_context_from_text(text):
    if not text:
        return {}

    found_info = {}

    pattern_domain = re.compile(
        r"中国计算机学会推荐.*?[会议|期刊][\s\n]*[（\(](.*?)[）\)]",
        re.DOTALL,
    )
    match_domain = pattern_domain.search(text)
    if match_domain:
        candidate = match_domain.group(1).strip().replace("\n", " ")
        if "说明" not in candidate and len(candidate) < 100:
            found_info["category"] = candidate

    match_type = re.search(r"中国计算机学会推荐.*?(期刊|会议)", text)
    if match_type:
        found_info["type"] = match_type.group(1)

    match_grade = re.search(r"[一二三]、\s*([ABC])\s*类", text)
    if match_grade:
        found_info["rank"] = match_grade.group(1)

    return found_info


def find_missing_context(pdf, start_page_idx, missing_keys):
    if not missing_keys:
        return {}

    found_results = {}
    limit_page = max(-1, start_page_idx - 20)

    for i in range(start_page_idx - 1, limit_page, -1):
        text = pdf.pages[i].extract_text() or ""
        info_in_page = get_context_from_text(text)
        for key in list(missing_keys):
            if key in info_in_page:
                found_results[key] = info_in_page[key]
                missing_keys.remove(key)
        if not missing_keys:
            break

    return found_results


def resolve_pdf_file():
    raw_dir = PROJECT_ROOT / "data" / "raw"
    preferred_names = [
        "中国计算机学会推荐国际学术会议和期刊目录第七版（2026年3月更新）.pdf",
        "中国计算机学会推荐国际学术会议和期刊目录第七版(2026年3月更新).pdf",
        "ccf-catalog-7th-edition-2026-03.pdf",
    ]

    for name in preferred_names:
        candidate = raw_dir / name
        if candidate.exists():
            return candidate

    pdf_files = sorted(raw_dir.glob("*.pdf"))
    if len(pdf_files) == 1:
        return pdf_files[0]
    if not pdf_files:
        raise FileNotFoundError(f"No PDF file found in: {raw_dir}")
    raise FileNotFoundError(
        f"Multiple PDF files found in {raw_dir}, please keep only one source PDF."
    )


def append_remark(remarks, label):
    if label not in remarks:
        remarks.append(label)


def build_remarks(row_bbox, yellow_rects, cyan_rects, red_char_bboxes, green_char_bboxes, page_lines, row_text):
    remarks = []
    is_physical_del = check_strikethrough(row_bbox, page_lines)
    is_text_stop = check_stop_keywords(row_text)

    # 2026 版封面说明：
    # 黄底 = 新增，红字 = 晋级，标蓝 = 降级，删除 = 删除，绿字 = 名称更新
    if check_overlap(row_bbox, yellow_rects):
        append_remark(remarks, "新增")
    if check_overlap(row_bbox, red_char_bboxes):
        append_remark(remarks, "晋级")
    if check_overlap(row_bbox, cyan_rects):
        append_remark(remarks, "降级")
    if check_overlap(row_bbox, green_char_bboxes):
        append_remark(remarks, "名称更新")
    if is_physical_del or is_text_stop:
        append_remark(remarks, "删除")
        if is_text_stop:
            append_remark(remarks, "已停办")

    return remarks


def row_to_dict(row):
    return {
        "category": row[0],
        "type": row[1],
        "rank": row[2],
        "page_id": row[3],
        "abbr": row[4],
        "full_name": row[5],
        "publisher": row[6],
        "url": row[7],
        "notes": row[8],
    }


def write_csv(rows, csv_path):
    header = [
        "category",
        "type",
        "rank",
        "page_id",
        "abbr",
        "full_name",
        "publisher",
        "url",
        "notes",
    ]
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(rows)


def write_json(rows, json_path):
    data = [row_to_dict(row) for row in rows]
    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def build_review_report(rows):
    review_rows = []
    seen_urls = {}

    for row in rows:
        item = row_to_dict(row)
        item["issues"] = []
        page_num = int(item["page_id"].split("-")[0])

        if not item["abbr"]:
            item["issues"].append("abbr_missing")

        if item["url"]:
            seen_urls.setdefault(item["url"], []).append(item)

        if page_num in {21, 22, 52, 53}:
            item["issues"].append("page_known_text_layer_issue")

        if "Trackat" in item["full_name"]:
            item["issues"].append("missing_space_in_title")

        if "andlearning" in item["full_name"]:
            item["issues"].append("missing_space_in_title")

        if "Symposiumona" in item["full_name"]:
            item["issues"].append("missing_space_in_title")

        if "Conferenceon" in item["full_name"]:
            item["issues"].append("missing_space_in_title")

        review_rows.append(item)

    for url, items in seen_urls.items():
        if len(items) < 2:
            continue

        page_set = {int(item["page_id"].split("-")[0]) for item in items}
        title_set = {item["full_name"] for item in items}

        if len(title_set) > 1:
            for item in items:
                if "duplicated_url_across_different_titles" not in item["issues"]:
                    item["issues"].append("duplicated_url_across_different_titles")

        if len(page_set) > 1:
            for item in items:
                if "duplicated_url_across_multiple_pages" not in item["issues"]:
                    item["issues"].append("duplicated_url_across_multiple_pages")

    return [row for row in review_rows if row["issues"]]


def write_review_report(review_rows, csv_path, json_path):
    fieldnames = [
        "page_id",
        "category",
        "type",
        "rank",
        "abbr",
        "full_name",
        "publisher",
        "url",
        "notes",
        "issues",
    ]

    with open(csv_path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in review_rows:
            output_row = row.copy()
            output_row["issues"] = "|".join(output_row["issues"])
            writer.writerow(output_row)

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(review_rows, file, ensure_ascii=False, indent=2)


def convert_ccf_pdf(pdf_path, csv_path, json_path, pages=None, write_review=False):
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    results = []
    current_context = {"category": "", "type": "", "rank": ""}
    buffer_row = None

    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        page_indices = parse_selected_pages(pages, total_pages)

        for idx in page_indices:
            page = pdf.pages[idx]
            text = page.extract_text() or ""
            page_info = get_context_from_text(text)
            current_context.update(page_info)

            missing_keys = [key for key, value in current_context.items() if not value]
            if missing_keys and idx > 0:
                recovered_info = find_missing_context(pdf, idx, missing_keys)
                current_context.update(recovered_info)

            yellow_rects = []
            cyan_rects = []
            page_lines = []

            for rect in page.rects:
                bbox = (rect["x0"], rect["top"], rect["x1"], rect["bottom"])
                if is_yellow_color(rect.get("non_stroking_color")):
                    yellow_rects.append(bbox)
                if is_cyan_color(rect.get("non_stroking_color")):
                    cyan_rects.append(bbox)
                if abs(rect["bottom"] - rect["top"]) < 2:
                    page_lines.append(bbox)

            for line in page.lines:
                page_lines.append((line["x0"], line["top"], line["x1"], line["bottom"]))

            red_char_bboxes = []
            green_char_bboxes = []
            for char in page.chars:
                if is_red_color(char.get("non_stroking_color")):
                    red_char_bboxes.append((char["x0"], char["top"], char["x1"], char["bottom"]))
                if is_green_color(char.get("non_stroking_color")):
                    green_char_bboxes.append((char["x0"], char["top"], char["x1"], char["bottom"]))

            processed_ids_in_page = set()
            tables = page.find_tables()

            for table in tables:
                if buffer_row:
                    results.append(buffer_row)
                    buffer_row = None

                table_data = table.extract()
                if not table_data:
                    continue

                for raw_row, row_obj in zip(table_data, table.rows):
                    first_cell = clean_text(raw_row[0]) if raw_row[0] else ""
                    if "序号" in first_cell or "简称" in first_cell:
                        continue

                    sub_rows = extract_sub_rows(raw_row)
                    row_bbox = row_obj.bbox

                    for sub_row_list in sub_rows:
                        row_cleaned = [clean_text(x) for x in sub_row_list]

                        if row_cleaned[0] and row_cleaned[0].isdigit():
                            if row_cleaned[0] in processed_ids_in_page:
                                continue
                            processed_ids_in_page.add(row_cleaned[0])

                            if buffer_row:
                                results.append(buffer_row)

                            remarks = build_remarks(
                                row_bbox,
                                yellow_rects,
                                cyan_rects,
                                red_char_bboxes,
                                green_char_bboxes,
                                page_lines,
                                row_cleaned,
                            )

                            cols = row_cleaned + [""] * 5
                            page_id = f"{idx + 1}-{cols[0]}"
                            buffer_row = [
                                current_context["category"],
                                current_context["type"],
                                current_context["rank"],
                                page_id,
                                normalize_abbr(cols[1]),
                                normalize_full_name(cols[2]),
                                normalize_publisher(cols[3]),
                                normalize_url(cols[4]),
                                " ".join(remarks).strip(),
                            ]
                        elif buffer_row:
                            extra_text = " ".join(x for x in row_cleaned if x)
                            buffer_row[5] = normalize_full_name(
                                (buffer_row[5] + " " + extra_text).strip()
                            )

                            merged_remarks = []
                            if buffer_row[8]:
                                merged_remarks.extend(buffer_row[8].split())
                            for remark in build_remarks(
                                row_bbox,
                                yellow_rects,
                                cyan_rects,
                                red_char_bboxes,
                                green_char_bboxes,
                                page_lines,
                                row_cleaned,
                            ):
                                append_remark(merged_remarks, remark)
                            buffer_row[8] = " ".join(merged_remarks).strip()

        if buffer_row:
            results.append(buffer_row)

    results = [normalize_row(row) for row in results]
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    write_csv(results, csv_path)
    write_json(results, json_path)
    if write_review:
        review_rows = build_review_report(results)
        write_review_report(review_rows, REVIEW_CSV_FILE, REVIEW_JSON_FILE)
    return len(results)


if __name__ == "__main__":
    args = parse_args()
    pdf_file = resolve_pdf_file()
    exported_count = convert_ccf_pdf(
        pdf_file,
        CSV_FILE,
        JSON_FILE,
        write_review=args.review,
    )
    print(f"Local parse done. Exported {exported_count} rows.")
    if args.review:
        print(f"Review report written to {REVIEW_CSV_FILE} and {REVIEW_JSON_FILE}.")
