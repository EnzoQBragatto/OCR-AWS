"""Extrai texto, formulários e tabelas de imagens usando Amazon Textract."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tiff", ".tif"}


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extrai conteúdo de imagens locais com Amazon Textract."
    )
    parser.add_argument("image", type=Path, help="Caminho para a imagem de entrada.")
    parser.add_argument(
        "--analysis",
        nargs="+",
        choices=("forms", "tables"),
        help="Recursos avançados opcionais: forms, tables.",
    )
    parser.add_argument(
        "--region", default=None, help="Região AWS (ex.: us-east-1)."
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("output"), help="Pasta de saída."
    )
    return parser.parse_args()


def validate_image(image_path: Path) -> None:
    if not image_path.is_file():
        raise ValueError(f"Arquivo não encontrado: {image_path}")
    if image_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        formats = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ValueError(f"Formato não suportado. Use: {formats}")
    if image_path.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("A imagem excede 5 MB. Reduza o arquivo antes de enviar.")


def get_lines(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [block for block in blocks if block.get("BlockType") == "LINE"]


def related_ids(block: dict[str, Any], relationship_type: str) -> list[str]:
    return [
        identifier
        for relation in block.get("Relationships", [])
        if relation.get("Type") == relationship_type
        for identifier in relation.get("Ids", [])
    ]


def block_text(block_id: str, blocks_by_id: dict[str, dict[str, Any]]) -> str:
    block = blocks_by_id.get(block_id, {})
    if block.get("BlockType") in {"WORD", "SELECTION_ELEMENT"}:
        return "X" if block.get("SelectionStatus") == "SELECTED" else block.get("Text", "")
    return " ".join(
        filter(None, (block_text(child, blocks_by_id) for child in related_ids(block, "CHILD")))
    )


def extract_forms(blocks: list[dict[str, Any]], blocks_by_id: dict[str, dict[str, Any]]) -> list[tuple[str, str]]:
    fields = []
    for block in blocks:
        if block.get("BlockType") != "KEY_VALUE_SET" or "KEY" not in block.get("EntityTypes", []):
            continue
        key = block_text(block.get("Id", ""), blocks_by_id)
        values = [block_text(value_id, blocks_by_id) for value_id in related_ids(block, "VALUE")]
        fields.append((key, " ".join(filter(None, values))))
    return fields


def extract_tables(blocks: list[dict[str, Any]], blocks_by_id: dict[str, dict[str, Any]]) -> list[list[list[str]]]:
    tables = []
    for table in (block for block in blocks if block.get("BlockType") == "TABLE"):
        cells = [blocks_by_id[cell_id] for cell_id in related_ids(table, "CHILD") if cell_id in blocks_by_id]
        max_row = max((cell.get("RowIndex", 0) for cell in cells), default=0)
        max_column = max((cell.get("ColumnIndex", 0) for cell in cells), default=0)
        if not max_row or not max_column:
            continue
        rows = [["" for _ in range(max_column)] for _ in range(max_row)]
        for cell in cells:
            row, column = cell.get("RowIndex", 0), cell.get("ColumnIndex", 0)
            if row and column:
                rows[row - 1][column - 1] = block_text(cell.get("Id", ""), blocks_by_id)
        tables.append(rows)
    return tables


def make_markdown(image_path: Path, response: dict[str, Any]) -> str:
    blocks = response.get("Blocks", [])
    lines = get_lines(blocks)
    text = "\n".join(block.get("Text", "") for block in lines)
    confidences = [block["Confidence"] for block in lines if "Confidence" in block]
    average = sum(confidences) / len(confidences) if confidences else 0
    blocks_by_id = {block.get("Id", ""): block for block in blocks}
    markdown = [
        "# Resultado da extração OCR",
        "",
        f"**Arquivo analisado:** `{image_path.name}`",
        f"**Linhas reconhecidas:** {len(lines)}",
        f"**Confiança média:** {average:.2f}%",
        "",
        "## Texto extraído",
        "",
        text or "_Nenhuma linha de texto foi reconhecida._",
        "",
    ]
    fields = extract_forms(blocks, blocks_by_id)
    if fields:
        markdown.extend(["## Campos do formulário", ""])
        markdown.extend(f"- **{key}:** {value}" for key, value in fields)
        markdown.append("")
    for index, table in enumerate(extract_tables(blocks, blocks_by_id), start=1):
        markdown.extend([f"## Tabela {index}", ""])
        markdown.append("| " + " | ".join(table[0]) + " |")
        markdown.append("| " + " | ".join("---" for _ in table[0]) + " |")
        markdown.extend("| " + " | ".join(row) + " |" for row in table[1:])
        markdown.append("")
    return "\n".join(markdown)


def save_results(
    image_path: Path, response: dict[str, Any], output_dir: Path
) -> tuple[Path, Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = image_path.stem
    text_path = output_dir / f"{stem}.txt"
    json_path = output_dir / f"{stem}.json"
    markdown_path = output_dir / f"{stem}.md"
    lines = get_lines(response.get("Blocks", []))

    text_path.write_text("\n".join(line.get("Text", "") for line in lines), encoding="utf-8")
    json_path.write_text(json.dumps(response, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown_path.write_text(make_markdown(image_path, response), encoding="utf-8")
    return text_path, json_path, markdown_path


def main() -> int:
    args = parse_arguments()
    try:
        import boto3
        from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
        from dotenv import load_dotenv

        load_dotenv()
        validate_image(args.image)
        image_bytes = args.image.read_bytes()
        region = args.region or os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        textract = boto3.client("textract", region_name=region)

        if args.analysis:
            feature_types = [item.upper() for item in args.analysis]
            response = textract.analyze_document(
                Document={"Bytes": image_bytes}, FeatureTypes=feature_types
            )
        else:
            response = textract.detect_document_text(Document={"Bytes": image_bytes})

        saved_files = save_results(args.image, response, args.output_dir)
        print("Extração concluída com sucesso.")
        for file_path in saved_files:
            print(f"- {file_path}")
        return 0
    except ValueError as error:
        print(f"Erro de validação: {error}", file=sys.stderr)
    except ModuleNotFoundError:
        print("Dependências ausentes. Execute: pip install -r requirements.txt", file=sys.stderr)
    except NoCredentialsError:
        print("Credenciais AWS não encontradas. Execute 'aws configure' ou use um .env.", file=sys.stderr)
    except (ClientError, BotoCoreError) as error:
        print(f"Erro ao chamar o Amazon Textract: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
