#!/usr/bin/env python3
"""
Static HTML Export Script
Generates a standalone HTML file from the current table data

Markdown parsing, detection, and stripping are loaded directly from
static/markdown_parser.js so exported files stay in sync with the main app.
"""

import json
import os
from datetime import datetime

def normalize_path(path):
    if os.name != 'nt':
        if path.lower().startswith('c:\\') or path.lower().startswith('c:/'):
            home = os.path.expanduser('~')
            rel_path = path[3:].replace('\\', '/')
            return os.path.join(home, rel_path)
        else:
            return path.replace('\\', '/')
    return path

# Paths
DATA_FILE = normalize_path(r'C:\@delta\ms1\flask\5018_cell\data.json')
STATE_FILE = normalize_path(r'C:\@delta\output\5018_output\sheet_active.json')
CUSTOM_SYNTAXES_FILE = normalize_path(r'C:\@delta\ms1\flask\5018_cell\custom_syntaxes.json')
OUTPUT_FILE = normalize_path(r'C:\@delta\db\5000_myhome\mycell.html')
PARSER_JS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'markdown_parser.js')

def load_data():
    """Load data from JSON file and state file"""
    data = {'sheets': [], 'activeSheet': 0}
    
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            file_data = json.load(f)
            data.update(file_data)
            
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, 'r', encoding='utf-8') as f:
            state_data = json.load(f)
            if 'activeSheet' in state_data:
                data['activeSheet'] = state_data['activeSheet']
                
    return data

def load_custom_syntaxes():
    """Load custom color syntaxes from JSON file"""
    if os.path.exists(CUSTOM_SYNTAXES_FILE):
        with open(CUSTOM_SYNTAXES_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def load_markdown_parser_js():
    """Load the shared browser markdown parser embedded in exported HTML"""
    with open(PARSER_JS_FILE, 'r', encoding='utf-8') as f:
        return f.read().replace('</', '<\\/')

def generate_static_html(data, custom_syntaxes, markdown_parser_js=None):
    """Generate static HTML from table data - matches main application exactly"""
    if markdown_parser_js is None:
        markdown_parser_js = load_markdown_parser_js()
    
    # Get current time for export info
    export_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    # Get active sheet
    active_sheet = data.get('activeSheet', 0)
    sheets = data.get('sheets', [])
    
    # Start building HTML with exact same structure as main app
    html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>My Cell Data - Static Export</title>
    <link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,PHN2ZyB2aWV3Qm94PSItNCAwIDY0IDY0IiB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIGZpbGw9IiMwMDAwMDAiPjxnIGlkPSJTVkdSZXBvX2JnQ2FycmllciIgc3Ryb2tlLXdpZHRoPSIwIj48L2c+PGcgaWQ9IlNWR1JlcG9fdHJhY2VyQ2FycmllciIgc3Ryb2tlLWxpbmVjYXA9InJvdW5kIiBzdHJva2UtbGluZWpvaW49InJvdW5kIj48L2c+PGcgaWQ9IlNWR1JlcG9faWNvbkNhcnJpZXIiPjxwYXRoIGQ9Ik01LjExMi4wMDZjLTIuODAyIDAtNS4wNzMgMi4yNzMtNS4wNzMgNS4wNzR2NTMuODQxYzAgMi44MDMgMi4yNzEgNS4wNzQgNS4wNzMgNS4wNzRoNDUuNzc0YzIuODAxIDAgNS4wNzQtMi4yNzEgNS4wNzQtNS4wNzR2LTM4LjYwNWwtMTguOTAyLTIwLjMxaC0zMS45NDZ6IiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGNsaXAtcnVsZT0iZXZlbm9kZCIgZmlsbD0iIzQ1QjA1OCI+PC9wYXRoPjxwYXRoIGQ9Ik0xOS40MjkgNTMuOTM4Yy0uMjE2IDAtLjQxNS0uMDktLjU0LS4yN2wtMy43MjgtNC45Ny0zLjc0NSA0Ljk3Yy0uMTI2LjE4LS4zMjQuMjctLjU0LjI3LS4zOTYgMC0uNzItLjMwNi0uNzItLjcyIDAtLjE0NC4wMzUtLjMwNi4xNDQtLjQzMmwzLjg5LTUuMTMxLTMuNjE5LTQuODI2Yy0uMDktLjEyNi0uMTQ1LS4yNy0uMTQ1LS40MTQgMC0uMzQyLjI4OC0uNzIuNzIxLS43Mi4yMTYgMCAuNDMyLjEwOC41NzYuMjg4bDMuNDM4IDQuNjI4IDMuNDM4LTQuNjQ2Yy4xMjctLjE4LjMyNC0uMjcuNTQxLS4yNy4zNzggMCAuNzM4LjMwNi43MzguNzIgMCAuMTQ0LS4wMzYuMjg4LS4xMjcuNDE0bC0zLjYxOSA0LjgwOCAzLjg5MSA1LjE0OWMuMDkuMTI2LjEyNS4yNy4xMjUuNDE0IDAgLjM5Ni0uMzI0LjczOC0uNzE5LjczOHptOS45ODktLjEyNmgtNS40NTVjLS41OTUgMC0xLjA4MS0uNDg2LTEuMDgxLTEuMDh2LTEwLjMxN2MwLS4zOTYuMzI0LS43Mi43NzQtLjcyLjM5NiAwIC43MjEuMzI0LjcyMS43MnYxMC4wNjVoNS4wNDFjLjM1OSAwIC42NDguMjg4LjY0OC42NDggMCAuMzk2LS4yODkuNjg0LS42NDguNjg0em02Ljk4Mi4yMTZjLTEuNzgyIDAtMy4xODgtLjU5NC00LjIxMy0xLjQ5NS0uMTYyLS4xNDQtLjIzNC0uMzQyLS4yMzQtLjU0IDAtLjM2LjI3LS43NTYuNzAyLS43NTYuMTQ0IDAgLjMwNi4wMzYuNDMzLjE0NC44MjguNzM4IDEuOTggMS4zMTQgMy4zNjcgMS4zMTQgMi4xNDMgMCAyLjgyNi0xLjE1MiAyLjgyNi0yLjA3MSAwLTMuMDk3LTcuMTExLTEuMzg2LTcuMTExLTUuNjcyIDAtMS45OCAxLjc2NC0zLjMzMSA0LjEyMy0zLjMzMSAxLjU0OCAwIDIuODgxLjQ2OCAzLjg1MyAxLjI3OC4xNjIuMTQ0LjI1My4zNDIuMjUzLjU0IDAgLjM2LS4zMDcuNzItLjcwMy43Mi0uMTQ1IDAtLjMwNy0uMDU0LS40MzItLjE2Mi0uODgzLS43Mi0xLjk4LTEuMDQ0LTMuMDc5LTEuMDQ0LTEuNDQgMC0yLjQ2Ny43NzQtMi40NjcgMS45MDkgMCAyLjcwMSA3LjExMiAxLjE1MiA3LjExMiA1LjYzNiAwIDEuNzQ4LTEuMTg4IDMuNTMtNC40MyAzLjUzeiIgZmlsbD0iI2ZmZmZmZiI+PC9wYXRoPjxwYXRoIGQ9Ik01NS45NTMgMjAuMzUydjFoLTEyLjgwMXMtNi4zMTItMS4yNi02LjEyNy02LjcwN2MwIDAgLjIwNyA1LjcwNyA2LjAwMiA1LjcwN2gxMi45MjZ6IiBmaWxsLXJ1bGU9ImV2ZW5vZGQiIGNsaXAtcnVsZT0iZXZlbm9kZCIgZmlsbD0iIzM0OUM0MiI+PC9wYXRoPjxwYXRoIGQ9Ik0zNy4wNDkgMHYxNC41NjFjMCAxLjY1NiAxLjEwNCA1Ljc5MSA2LjEwNCA1Ljc5MWgxMi44MDFsLTE4LjkwNS0yMC4zNTJ6IiBvcGFjaXR5PSIuNSIgZmlsbC1ydWxlPSJldmVub2RkIiBjbGlwLXJ1bGU9ImV2ZW5vZGQiIGZpbGw9IiNmZmZmZmYiPjwvcGF0aD48L2c+PC9zdmc+">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500;1,600;1,700&display=swap" rel="stylesheet">
    <!-- KaTeX for Math Rendering -->
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css" integrity="sha384-n8MVd4RsNIU0tAv4ct0nTaAbDJwPJzDEaqSD1odI+WdtXRGWt2kTvGFasHpSy3SV" crossorigin="anonymous">
    <script src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js" integrity="sha384-XjKyOOlGwcjNTAIQHIpgOno0Hl1YQqzUOEleOLALmuqehneUG+vnGctmUb0ZY0l8" crossorigin="anonymous"></script>
    <style>
        :root {
            --grid-line-color: #dddddd;
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: #f5f5f5;
            padding: 20px;
        }

        /* Mobile-first responsive design */
        @media (max-width: 768px) {
            body {
                padding: 10px;
            }
        }

        .container {
            max-width: 100%;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            display: flex;
            flex-direction: column;
            height: calc(100vh - 40px);
            overflow: hidden;
        }

        .sheet-tabs {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 10px 20px;
            background: #f8f9fa;
            border-bottom: 1px solid #ddd;
            flex-wrap: nowrap;
            overflow-x: auto;
            overflow-y: visible;
        }

        .main-header {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 8px 20px;
            background: white;
            border-bottom: 1px solid #eee;
            min-height: 40px;
        }

        .current-sheet-title {
            font-size: 16px;
            font-weight: 600;
            color: #333;
            white-space: nowrap;
        }

        .current-category-title {
            font-size: 13px;
            color: #666;
            white-space: nowrap;
        }

        .header-separator {
            color: #ccc;
            margin: 0 4px;
        }

        /* Toast Notifications */
        .toast {
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: #333;
            color: white;
            padding: 12px 24px;
            border-radius: 4px;
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
            display: none;
            z-index: 10000;
            font-size: 14px;
            transition: opacity 0.3s, transform 0.3s;
            opacity: 0;
            transform: translateY(20px);
        }

        .toast.show {
            display: block;
            opacity: 1;
            transform: translateY(0);
        }

        .toast.success { background-color: #28a745; }
        .toast.error { background-color: #dc3545; }
        .toast.info { background-color: #17a2b8; }
        .toast.warning { background-color: #ffc107; color: #333; }

        .header-info-wrapper {
            display: flex;
            align-items: baseline;
            overflow: hidden;
            white-space: nowrap;
            text-overflow: ellipsis;
        }



        .search-box {
            display: flex;
            align-items: center;
            gap: 5px;
            padding: 4px 8px;
            background: white;
            border: 1px solid #ddd;
            border-radius: 4px;
            transition: all 0.2s;
        }

        .search-box:focus-within {
            border-color: #007bff;
            box-shadow: 0 0 0 3px rgba(0, 123, 255, 0.1);
        }

        .search-box input {
            border: none;
            outline: none;
            padding: 6px 8px;
            font-size: 14px;
            width: 200px;
            background: transparent;
        }

        .btn-clear-search {
            background: none;
            border: none;
            color: #999;
            font-size: 20px;
            cursor: pointer;
            padding: 0 4px;
            line-height: 1;
            transition: color 0.2s;
            display: none;
        }

        .btn-clear-search:hover {
            color: #dc3545;
        }

        .search-box input:not(:placeholder-shown) ~ .btn-clear-search {
            display: block;
        }

        /* Search highlight */
        .search-highlight {
            background: rgba(255, 235, 59, 0.5) !important;
        }

        .button-group {
            display: flex;
            gap: 4px;
            align-items: center;
            padding: 4px;
            background: #f8f9fa;
            border: 1px solid #ddd;
            border-radius: 4px;
        }

        .btn-icon-toggle {
            display: flex;
            align-items: center;
            justify-content: center;
            background: white;
            border: 1px solid #ddd;
            border-radius: 4px;
            width: 32px;
            height: 32px;
            cursor: pointer;
            user-select: none;
            transition: all 0.2s;
            position: relative;
        }

        .btn-icon-toggle:hover {
            background: #e9ecef;
            border-color: #007bff;
        }

        .btn-icon-toggle input[type="checkbox"] {
            position: absolute;
            opacity: 0;
            cursor: pointer;
            width: 100%;
            height: 100%;
            margin: 0;
        }

        .btn-icon-toggle span {
            font-size: 16px;
            pointer-events: none;
        }

        .btn-icon-toggle input[type="checkbox"]:checked + span {
            opacity: 1;
        }

        .btn-icon-toggle input[type="checkbox"]:not(:checked) + span {
            opacity: 0.4;
        }

        .font-size-control {
            display: flex;
            align-items: center;
            gap: 5px;
            padding: 4px 8px;
            background: #f8f9fa;
            border: 1px solid #ddd;
            border-radius: 4px;
        }

        .font-size-label {
            font-size: 13px;
            font-weight: 500;
            color: #333;
        }

        .btn-font-size {
            background: white;
            border: 1px solid #ddd;
            border-radius: 4px;
            width: 28px;
            height: 28px;
            font-size: 16px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
            flex-shrink: 0;
        }

        .btn-font-size:hover {
            background: #e9ecef;
            border-color: #007bff;
            transform: scale(1.05);
        }

        .font-size-display {
            min-width: 40px;
            text-align: center;
            font-size: 13px;
            font-weight: 500;
            color: #333;
        }

        .header-font-size-display {
            min-width: 32px;
            text-align: center;
            font-size: 10px;
            font-weight: 600;
            color: #444;
            background: #f0f0f0;
            border: 1px solid #ddd;
            border-radius: 3px;
            padding: 0 3px;
            height: 20px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            opacity: 0.7;
        }

        .export-info {
            margin-left: auto;
            color: #666;
            font-size: 12px;
            padding: 8px 15px;
            background: #fff;
            border: 1px solid #ddd;
            border-radius: 4px;
        }

        /* Responsive column width variables */
        :root {
            --base-column-width: 150px;
            --row-number-width: 60px;
        }

        .table-container {
            flex: 1;
            overflow: auto;
            padding: 0 20px;
        }

        table {
            width: 100%;
            border-collapse: separate;
            border-spacing: 0;
            background: white;
            table-layout: fixed;
        }

        th, td {
            border: 1px solid var(--grid-line-color);
            padding: 8px;
            text-align: left;
            position: relative;
            box-sizing: border-box;
        }

        /* Cell complete checkmark */
        td.cell-complete::before {
            content: "✓";
            position: absolute;
            top: 2px;
            left: 2px;
            background: #28a745;
            color: white;
            border-radius: 50%;
            width: 16px;
            height: 16px;
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 10px;
            font-weight: bold;
            z-index: 10;
            pointer-events: none;
        }

        /* Gray out completed cells */
        td.cell-complete {
            background-color: #e9ecef !important;
            opacity: 0.7;
            color: #6c757d;
            position: relative;
        }

        /* Add vertical lines over completed cells */
        td.cell-complete::after {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-image: repeating-linear-gradient(
                90deg,
                transparent,
                transparent 15px,
                #999 15px,
                #999 17px
            );
            pointer-events: none;
            z-index: 100;
        }

        /* Ensure cell content is positioned below the lines */
        td.cell-complete .cell-content {
            position: relative;
            z-index: 0;
        }

        th {
            background: #f8f9fa;
            font-weight: 600;
            color: #333;
            position: sticky;
            top: 0;
            z-index: 10;
        }

        .header-cell {
            display: flex;
            align-items: center;
            gap: 2px;
            overflow: visible;
            position: relative;
            padding: 0 4px;
            min-width: 0;
            height: 100%;
        }

        .header-toggle-container {
            display: flex;
            align-items: center;
            gap: 2px;
            z-index: 10;
            background: rgba(248, 249, 250, 0.8);
            padding: 2px;
            border-radius: 4px;
            flex-shrink: 0;
        }

        .btn-header-toggle {
            background: #f0f0f0;
            border: 1px solid #ddd;
            border-radius: 3px;
            cursor: pointer;
            font-size: 10px;
            width: 20px;
            height: 20px;
            display: flex;
            align-items: center;
            justify-content: center;
            transition: all 0.2s;
            opacity: 0.6;
            filter: grayscale(1);
            padding: 0;
        }

        .btn-header-toggle svg {
            width: 12px;
            height: 12px;
            stroke: #444;
            flex-shrink: 0;
        }

        .btn-header-toggle:hover {
            background: #e0e0e0;
            opacity: 1;
        }

        .btn-header-toggle:hover svg {
            stroke: #111;
        }

        .btn-header-toggle.active {
            background: #00ff9d;
            border-color: #00cc7a;
            opacity: 1;
            filter: grayscale(0);
            box-shadow: 0 0 4px rgba(0, 255, 157, 0.4);
        }

        .btn-header-toggle.active svg {
            stroke: #006644;
        }

        .btn-header-toggle:disabled {
            cursor: not-allowed;
            opacity: 0.3;
        }

        .btn-header-toggle:disabled svg {
            stroke: #bbb;
        }

        .btn-header-bookmark {
            background: #fff8e1 !important;
            border-color: #f59e0b !important;
            opacity: 1 !important;
            filter: none !important;
        }
        .btn-header-bookmark svg {
            stroke: #d97706 !important;
        }
        .btn-header-bookmark:hover {
            background: #f59e0b !important;
            border-color: #d97706 !important;
            opacity: 1 !important;
            filter: none !important;
        }
        .btn-header-bookmark:hover svg {
            stroke: #fff !important;
        }

        .header-toggle-group {
            display: flex;
            align-items: center;
            gap: 2px;
            border: 1px solid #7ab3e0;
            border-radius: 4px;
            padding: 1px;
            margin-left: 3px;
            background: rgba(100, 170, 230, 0.08);
        }

        .header-toggle-group .btn-header-toggle {
            background: #ddeeff;
            border-color: #7ab3e0;
        }

        .header-toggle-group .btn-header-toggle svg {
            stroke: #2266aa;
        }

        #btnPrevRow, #btnNextRow {
            background: #1a56db;
            border-color: #1044b0;
            opacity: 0.85;
        }

        #btnPrevRow svg, #btnNextRow svg {
            stroke: #ffffff;
        }

        #btnPrevRow:hover, #btnNextRow:hover {
            background: #1044b0;
            opacity: 1;
        }

        #btnPrevRow:disabled, #btnNextRow:disabled {
            background: #c8d8f0;
            border-color: #aac4dd;
            opacity: 0.5;
        }

        #btnPrevRow:disabled svg, #btnNextRow:disabled svg {
            stroke: #7a9abf;
        }

        .header-toggle-group .btn-header-toggle:hover {
            background: #bbddff;
        }

        .header-toggle-group .btn-header-toggle:disabled svg {
            stroke: #aac4dd;
        }

        .header-toggle-group .btn-header-toggle.active {
            background: #00ff9d;
            border-color: #00cc7a;
            box-shadow: 0 0 4px rgba(0, 255, 157, 0.4);
        }

        .header-toggle-group .btn-header-toggle.active svg {
            stroke: #006644;
        }

        .single-row-counter {
            font-size: 11px;
            font-family: 'JetBrains Mono', monospace;
            color: #1a56db;
            background: rgba(26, 86, 219, 0.05);
            border: 1px solid rgba(26, 86, 219, 0.2);
            padding: 1px 6px;
            border-radius: 2px;
            min-width: 45px;
            text-align: center;
            font-weight: 600;
            margin: 0 4px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            height: 22px;
            vertical-align: middle;
            cursor: pointer;
            transition: all 0.2s;
        }

        .single-row-counter:hover {
            background: rgba(26, 86, 219, 0.1);
            border-color: #1a56db;
        }

        .column-name {
            flex: 1;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .row-number {
            background: #f8f9fa;
            font-weight: 600;
            text-align: left;
            white-space: nowrap;
            width: var(--row-number-width);
            min-width: var(--row-number-width);
            padding: 0 5px;
            font-family: monospace;
            font-size: 12px;
            vertical-align: middle;
            display: table-cell;
            line-height: 1.2;
        }

        /* Hide row numbers when toggle is off */
        .hide-row-numbers .row-number {
            display: none;
        }

        .cell-content {
            width: 100%;
            border: none;
            padding: 8px 12px 6px 12px;
            font-family: Vrinda, 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: transparent;
            box-sizing: border-box;
            pointer-events: none;
            white-space: nowrap;
            overflow: visible;
            text-overflow: ellipsis;
            line-height: 1.4;
            position: relative;
            display: block;
        }

        .cell-content img, .standard-markdown-preview img {
            display: inline-block;
            max-width: 100% !important;
            max-height: 320px;
            box-sizing: border-box;
            object-fit: contain;
            vertical-align: middle;
        }

        /* Markdown formatting in static export */
        .cell-content strong {
            font-weight: bold;
            color: inherit;
        }

        /* Standard Markdown mode — block-level rendering for website-pasted content */
        .standard-markdown-preview { white-space: normal !important; }
        .standard-markdown-preview p { margin: 0 0 0.6em 0; line-height: 1.5; }
        .standard-markdown-preview p:last-child { margin-bottom: 0; }
        .standard-markdown-preview h1,.standard-markdown-preview h2,.standard-markdown-preview h3,
        .standard-markdown-preview h4,.standard-markdown-preview h5,.standard-markdown-preview h6
            { font-weight: 700; margin: 0.5em 0 0.25em 0; line-height: 1.3; }
        .standard-markdown-preview h1 { font-size: 1.6em; }
        .standard-markdown-preview h2 { font-size: 1.35em; }
        .standard-markdown-preview h3 { font-size: 1.15em; }
        .standard-markdown-preview h4 { font-size: 1.05em; }
        .standard-markdown-preview h5 { font-size: 0.95em; }
        .standard-markdown-preview h6 { font-size: 0.85em; }
        .standard-markdown-preview ul,.standard-markdown-preview ol
            { margin: 0.3em 0 0.6em 0; padding-left: 1.5em; }
        .standard-markdown-preview li { margin: 0.15em 0; line-height: 1.5; }
        .standard-markdown-preview blockquote
            { border-left: 3px solid #aaa; margin: 0.4em 0; padding: 0.2em 0.8em; color: #888; font-style: italic; }
        .standard-markdown-preview pre
            { background: #1e1e1e; color: #d4d4d4; border-radius: 4px; padding: 8px 10px;
              overflow-x: auto; font-size: 0.88em; margin: 0.4em 0; white-space: pre; }
        .standard-markdown-preview pre code { background: none; border: none; padding: 0; color: inherit; }
        .standard-markdown-preview hr { border: none; border-top: 1px solid #ccc; margin: 0.6em 0; }
        .standard-markdown-preview table { border-collapse: collapse; width: 100%; margin: 0.4em 0; font-size: 0.95em; }
        .standard-markdown-preview th,.standard-markdown-preview td
            { border: 1px solid #ccc; padding: 4px 8px; text-align: left; }
        .standard-markdown-preview th { background: rgba(0,0,0,0.06); font-weight: 600; }
        .standard-markdown-preview .katex-display { overflow-x: visible; overflow-y: visible; margin: 0.4em 0; }
        .standard-markdown-preview .katex-html { overflow-x: visible !important; }

        /* Text wrapping enabled */
        .wrap-enabled td:not(.row-number) {
            white-space: normal;
            overflow: visible;
            word-wrap: break-word;
            word-break: break-word;
            vertical-align: top;
        }

        .wrap-enabled .cell-content {
            white-space: pre-wrap;
            word-wrap: break-word;
            overflow: visible;
            text-overflow: clip;
            line-height: 1.4;
        }

        /* Markdown formatting works with wrap mode */
        .wrap-enabled .cell-content strong {
            font-weight: bold;
        }

        /* Default row height when wrap is enabled - keep same as normal */
        .wrap-enabled tr {
            height: 40px;
        }

        /* Only expand rows that actually have wrapped content */
        .wrap-enabled tr.has-wrapped-content {
            height: auto !important;
        }

        /* Keep row numbers centered vertically */
        .wrap-enabled .row-number {
            vertical-align: middle;
        }

        /* For rows without wrapped content, keep normal height */
        .wrap-enabled tr:not(.has-wrapped-content) td:not(.row-number) {
            height: 40px;
        }

        td.merged-cell {
            vertical-align: middle;
            padding: 0 !important;
            position: relative;
        }

        td.merged-cell .cell-content {
            position: absolute;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            padding: 8px;
            font-size: 14px;
            background: transparent;
            resize: none;
            font-family: inherit;
            overflow: auto;
            box-sizing: border-box;
            white-space: pre-wrap;
            word-wrap: break-word;
            line-height: 1.4;
        }

        tr {
            height: 40px;
        }

        .no-data {
            text-align: center;
            color: #666;
            font-style: italic;
            padding: 40px;
        }

        /* Mobile responsive adjustments */
        @media (max-width: 768px) {
            :root {
                --base-column-width: 120px;
                --row-number-width: 50px;
            }

            body {
                padding: 10px;
            }

            .container {
                height: calc(100vh - 20px);
            }

            .table-container {
                padding: 0 10px;
                overflow-x: auto;
                -webkit-overflow-scrolling: touch;
                min-width: 100%;
            }

            table {
                min-width: 600px;
            }

            /* Make columns more flexible on mobile */
            th, td {
                min-width: 80px !important;
                padding: 6px 4px;
            }

            .row-number {
                width: var(--row-number-width) !important;
                min-width: var(--row-number-width) !important;
                font-size: 11px;
                padding: 0 3px;
            }

            /* Adjust sheet tabs for mobile */
            .sheet-tabs {
                padding: 8px 10px;
                gap: 5px;
                flex-wrap: nowrap;
                overflow-x: auto;
            }

            .main-header {
                padding: 8px 10px;
            }
            
            .current-sheet-title {
                font-size: 15px;
            }

            .category-controls {
                flex-shrink: 0;
            }

            .sheet-controls {
                flex-shrink: 0;
            }

            .category-selector {
                min-width: 120px;
            }

            .sheet-selector {
                min-width: 120px;
            }

            .search-box {
                min-width: 150px;
            }

            .button-group {
                flex-shrink: 0;
            }

            .font-size-control {
                flex-shrink: 0;
            }

            .export-info {
                display: none;
            }

            /* Adjust column headers */
            .header-cell {
                padding-left: 20px;
            }
        }

        /* Tablet responsive adjustments */
        @media (min-width: 769px) and (max-width: 1024px) {
            :root {
                --base-column-width: 130px;
                --row-number-width: 55px;
            }
        }

        /* Large screen adjustments */
        @media (min-width: 1200px) {
            :root {
                --base-column-width: 180px;
                --row-number-width: 70px;
            }
        }

        /* Sidebar Navigation - Cyberpunk Theme */
        .sidebar {
            position: fixed;
            top: 0;
            left: -300px;
            width: 300px;
            height: 100%;
            background: #050505; /* Black */
            border-right: 1px solid #1a1a1a;
            box-shadow: 0 0 20px rgba(0, 0, 0, 0.5);
            z-index: 1000;
            transition: left 0.3s cubic-bezier(0.4, 0.0, 0.2, 1);
            display: flex;
            flex-direction: column;
        }

        .sidebar.show {
            left: 0;
        }

        .sidebar-overlay {
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0, 0, 0, 0.7);
            z-index: 999;
            display: none;
            backdrop-filter: blur(2px);
        }

        .sidebar-overlay.show {
            display: block;
        }

        .sidebar-tree {
            flex: 1;
            overflow-y: auto;
            padding: 10px 0;
        }

        .btn-menu {
            background: none;
            border: 1px solid #ddd;
            border-radius: 4px;
            width: 36px;
            height: 36px;
            font-size: 20px;
            cursor: pointer;
            display: flex;
            align-items: center;
            justify-content: center;
            margin-right: 15px;
            transition: all 0.2s;
        }

        .btn-menu:hover {
            background: #f0f0f0;
            border-color: #007bff;
        }

        .current-sheet-info {
            display: flex;
            flex-direction: column;
            gap: 2px;
            flex: 1;
            position: relative;
        }

        .current-sheet-info > div[onclick] {
            position: relative;
            padding-right: 20px;
        }

        .current-sheet-info > div[onclick]::after {
            content: '▼';
            position: absolute;
            right: 0;
            top: 50%;
            transform: translateY(-50%);
            font-size: 10px;
            opacity: 0.6;
            transition: opacity 0.2s;
        }

        .current-sheet-info > div[onclick]:hover::after {
            opacity: 1;
        }

        .current-sheet-title {
            font-size: 16px;
            font-weight: 600;
            color: #333;
        }

        .current-category-title {
            font-size: 12px;
            color: #666;
        }

        .subsheet-dropdown-menu {
            position: absolute;
            top: 100%;
            left: 0;
            background: white;
            border: 1px solid #ddd;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
            min-width: 250px;
            max-height: 90vh;
            overflow-y: hidden;
            z-index: 1000;
            margin-top: 5px;
            display: none;
            flex-direction: column;
        }

        .subsheet-search-wrapper {
            padding: 4px 8px;
            border-bottom: 1px solid #eee;
        }

        #subsheetSearchInput {
            width: 100%;
            padding: 4px 8px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 13px;
            outline: none;
            box-sizing: border-box;
        }

        #subsheetSearchInput:focus {
            border-color: #007bff;
        }

        .subsheet-items-container {
            overflow-y: auto;
            overflow-x: hidden;
            -webkit-overflow-scrolling: touch;
            touch-action: pan-y;
            flex: 1;
            display: flex;
            flex-direction: column;
            gap: 2px;
        }

        .subsheet-dropdown-item {
            padding: 6px 12px;
            margin-right: 5px;
            cursor: pointer;
            display: flex;
            align-items: center;
            gap: 8px;
            border: 1px solid #f0f0f0;
            transition: all 0.2s;
            color: #333;
            font-size: 13px;
            box-sizing: border-box;
        }

        .subsheet-dropdown-item:hover {
            background: #f8f9fa;
            transform: translateX(2px);
        }

        .subsheet-dropdown-item.active {
            background: #e7f3ff;
            color: #007bff;
            font-weight: 600;
        }

        /* Tree Items - Cyberpunk Theme */
        .tree-item {
            display: flex;
            align-items: center;
            padding: 8px 15px;
            cursor: pointer;
            user-select: none;
            transition: all 0.2s;
            color: #cccccc;
            font-size: 14px;
            border-left: 3px solid transparent;
        }

        .tree-item:hover {
            background: rgba(0, 255, 65, 0.05); /* Faint neon green */
            color: #ffffff;
            border-left-color: rgba(0, 255, 65, 0.4);
        }

        .tree-item.active {
            background: rgba(0, 255, 65, 0.1);
            color: #00ff41; /* Neon Green */
            border-left-color: #00ff41;
            border-right: none;
            text-shadow: 0 0 8px rgba(0, 255, 65, 0.3);
        }

        .tree-category {
            margin-bottom: 4px;
        }

        .tree-category-header {
            display: flex;
            align-items: center;
            gap: 8px;
            font-weight: 700;
            color: #00d2ff;
            text-transform: uppercase;
            font-size: 12px;
            letter-spacing: 0.5px;
            padding: 8px 12px;
            border-radius: 0;
        }

        .tree-category-header:hover {
            background: rgba(0, 210, 255, 0.1);
            color: #ffffff;
        }

        .tree-category-content {
            padding-left: 0;
            overflow: hidden;
            transition: max-height 0.3s ease-out;
        }

        .tree-category.collapsed .tree-category-content {
            display: none;
        }

        .tree-sheet {
            padding-left: 32px;
            display: flex;
            align-items: center;
            gap: 6px;
            border-radius: 0;
            margin: 0;
            position: relative;
            padding-top: 6px;
            padding-bottom: 6px;
        }

        /* Vertical line connecting items */
        .tree-sheet::before {
            content: '';
            position: absolute;
            left: 20px;
            top: 0;
            bottom: 50%;
            width: 1px;
            background: #333;
        }

        /* Horizontal line (L shape) */
        .tree-sheet::after {
            content: '';
            position: absolute;
            left: 20px;
            top: 50%;
            width: 12px;
            height: 1px;
            background: #333;
        }

        /* Last item - only show L corner, no line below */
        .tree-sheet.last::before {
            bottom: 50%;
        }

        .tree-icon {
            font-size: 16px;
            width: 20px;
            text-align: center;
            flex-shrink: 0;
        }

        .tree-label {
            flex: 1;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        @media print {
            body {
                background: white;
                padding: 0;
            }
            
            .container {
                box-shadow: none;
                height: auto;
            }
            
            .sheet-tabs {
                display: none;
            }
        }

        /* Markdown formatting styles */
        strong {
            font-weight: bold;
        }

        em {
            font-style: italic;
        }

        code {
            background: #fffbe6;
            border: 1px solid #d1d5da;
            border-radius: 4px;
            padding: 2px 6px;
            font-family: ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, monospace;
            font-size: 0.9em;
            color: #24292e;
            line-height: 1.6;
            box-decoration-break: clone;
            -webkit-box-decoration-break: clone;
        }

        mark {
            background: #000000;
            color: #ffffff;
            padding: 2px 6px;
            border-radius: 3px;
            display: inline;
            vertical-align: baseline;
            line-height: 1.3;
            box-decoration-break: clone;
            -webkit-box-decoration-break: clone;
            word-break: normal;
            overflow-wrap: break-word;
        }

        del {
            text-decoration: line-through;
            color: #999;
        }

        /* IMPORTANT: When adding new markdown syntax, add CSS styling here */
        /* These styles must match static/style.css .markdown-preview styles */
        sup {
            vertical-align: super;
            font-size: 0.75em;
            line-height: 0;
        }

        sub {
            vertical-align: sub;
            font-size: 0.75em;
            line-height: 0;
        }

        u {
            text-decoration: underline;
        }

        a {
            color: #007bff;
            text-decoration: underline;
            cursor: pointer;
            pointer-events: auto;
            position: relative;
            z-index: 2;
        }

        a:hover {
            color: #0056b3;
            text-decoration: none;
        }

        /* Internal Sheet Links */
        .sheet-link {
            text-decoration: none !important;
            color: inherit !important;
            cursor: pointer;
            border-bottom: 1px dashed rgba(0, 123, 255, 0.4); /* Subtle indicator instead of underline */
        }

        .sheet-link:hover {
            border-bottom-style: solid;
            color: #007bff !important;
            background-color: rgba(0, 123, 255, 0.05);
        }

        .file-link-wrap {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            margin: 0 2px;
            vertical-align: middle;
        }

        .file-link-open-btn {
            appearance: none;
            border: 1px solid rgba(0, 123, 255, 0.35);
            background: rgba(0, 123, 255, 0.08);
            color: #007bff;
            font: inherit;
            font-size: 0.82em;
            line-height: 1;
            padding: 2px 8px;
            border-radius: 4px;
            cursor: pointer;
            white-space: nowrap;
        }

        .file-link-open-btn:hover {
            background: rgba(0, 123, 255, 0.15);
            border-color: rgba(0, 123, 255, 0.55);
        }

        .file-link-open-btn:active {
            transform: translateY(1px);
        }

        /* Markdown Grid Table Styles (CSS Grid - no <table> elements) */
        .md-grid {
            display: grid;
            grid-template-columns: repeat(var(--cols), auto);
            gap: 0;
            margin: 4px 0;
            font-size: inherit;
            font-family: inherit;
            width: fit-content;
            max-width: 100%;
        }

        .md-cell {
            padding: 2px 12px;
            border: none;
            border-right: 3px solid #000000;
            background: transparent;
            overflow: visible;
            word-break: break-word;
            white-space: normal;
            min-width: 80px;
            max-width: 100%;
            /* Hanging indent for wrapped text - like lists */
            text-indent: -1em;
            padding-left: calc(12px + 1em);
        }

        /* Remove right border from last cell in each row */
        .md-cell:nth-child(var(--cols)n) {
            border-right: none;
        }

        /* Left border on first cell of each row */
        .md-cell.md-first-col {
            border-left: 3px solid #000000;
        }

        /* Top border on entire grid (first row top edge) */
        .md-grid {
            border-top: 2px solid #000000;
            border-bottom: 2px solid #000000;
        }

        .md-header {
            background: transparent;
            font-weight: 600;
            border-bottom: 2px solid #000000;
            white-space: normal;
            word-break: break-word;
        }

        .md-ruled .md-cell {
            border-bottom: 1px solid #000000;
        }

        .md-ruled .md-header {
            border-bottom: 2px solid #000000;
        }

        .md-empty {
            color: #aaa;
            background: transparent;
            text-align: center;
            font-size: 1.2em;
            font-weight: bold;
            opacity: 0.6;
        }

        /* Rowspan borders - add thin black line below cells in rows that contain rowspan */
        .md-cell.md-rowspan-row {
            border-bottom: 1px solid #000000;
        }

        /* Top border for first row in rowspan tables */
        .md-cell.md-rowspan-top {
            border-top: 1px solid #000000;
        }

        /* Let coloured text / background css shine through */
        .md-grid strong {
            font-weight: bold;
        }

        .md-grid em {
            font-style: italic;
        }

        .md-grid code {
            background: #fffbe6;
            border: 1px solid #d1d5da;
            border-radius: 4px;
            padding: 2px 4px;
            font-family: ui-monospace, SFMono-Regular, SF Mono, Menlo, Consolas, Liberation Mono, monospace;
            font-size: 0.9em;
            color: #24292e;
        }

        .md-grid a {
            color: #007bff;
            text-decoration: underline;
        }

        /* Collapsible text styling */
        .collapsible-wrapper {
            display: inline-flex;
            align-items: baseline;
            gap: 4px;
            vertical-align: baseline;
        }

        .collapsible-toggle {
            background: #f0f0f0;
            border: 1px solid #ccc;
            border-radius: 4px;
            padding: 2px 6px;
            cursor: pointer;
            font-size: 14px;
            transition: all 0.2s;
            line-height: 1;
            vertical-align: baseline;
        }

        .collapsible-toggle:hover {
            background: #007bff;
            border-color: #007bff;
            transform: scale(1.1);
        }

        .collapsible-content {
            display: inline;
            vertical-align: baseline;
        }

        /* Word Connector */
        .word-connector {
            position: relative;
            display: inline-block;
            padding-bottom: 12px;
        }

        .word-connector-line {
            position: absolute;
            bottom: 0;
            height: 12px;
            pointer-events: none;
            z-index: 1;
            overflow: visible;
        }

        /* Correct Answer Highlight */
        .correct-answer {
            background-color: transparent;
            color: inherit;
            border-radius: 3px;
            cursor: pointer;
            transition: all 0.3s ease;
            padding: 0 2px;
        }

        .correct-answer.revealed {
            background-color: #29e372;
            color: black;
            padding: 0 4px;
        }

        /* Sub-Sheet Navigation Bar (Deprecated in static export) */
        .subsheet-bar {
            display: none;
        }

        /* Settings Modal */
        .modal {
            position: fixed;
            z-index: 3000;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            background-color: rgba(0, 0, 0, 0.5);
            display: flex;
            align-items: center;
            justify-content: center;
        }

        .modal-content {
            background-color: white;
            border-radius: 8px;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
            max-width: 600px;
            width: 90%;
            max-height: 80vh;
            overflow-y: auto;
        }

        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 20px;
            border-bottom: 1px solid #ddd;
        }

        .modal-header h2 {
            margin: 0;
            font-size: 24px;
        }

        .close {
            font-size: 28px;
            font-weight: bold;
            color: #999;
            cursor: pointer;
            transition: color 0.2s;
        }

        .close:hover {
            color: #333;
        }

        .settings-content {
            padding: 20px;
        }

        .settings-section {
            margin-bottom: 20px;
        }

        .settings-section-title {
            font-size: 18px;
            margin-bottom: 15px;
            color: #333;
        }

        .settings-item {
            margin-bottom: 20px;
        }

        .settings-item-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }

        .settings-label {
            font-weight: 600;
            color: #333;
        }

        .btn-reset {
            background: #f0f0f0;
            border: 1px solid #ddd;
            border-radius: 4px;
            padding: 4px 12px;
            cursor: pointer;
            font-size: 12px;
            transition: all 0.2s;
        }

        .btn-reset:hover {
            background: #e0e0e0;
        }

        .color-picker-group {
            display: flex;
            gap: 10px;
            align-items: flex-start;
        }

        .color-picker-wrapper {
            display: flex;
            flex-direction: column;
            gap: 5px;
            align-items: center;
        }

        .color-picker-wrapper input[type="color"] {
            width: 60px;
            height: 40px;
            border: 1px solid #ddd;
            border-radius: 4px;
            cursor: pointer;
        }

        .color-picker-label {
            font-size: 12px;
            color: #666;
            text-align: center;
            white-space: nowrap;
        }

        .color-input-wrapper {
            display: flex;
            align-items: center;
            border: 1px solid #ddd;
            border-radius: 4px;
            padding: 8px 12px;
            background: white;
            height: 40px;
        }

        .color-input-prefix {
            font-weight: bold;
            color: #666;
            margin-right: 4px;
        }

        .color-input-wrapper input {
            border: none;
            outline: none;
            width: 80px;
            font-family: monospace;
            font-size: 14px;
        }

        .settings-description {
            font-size: 13px;
            color: #666;
            margin-top: 8px;
        }
        
        /* F1 Modal Styles */
        .f1-modal {
            max-width: 800px;
            width: 90%;
            height: 80vh;
            display: flex;
            flex-direction: column;
            padding: 0;
            overflow: hidden;
        }

        .f1-content {
            display: flex;
            flex: 1;
            overflow: hidden;
            border-top: 1px solid #eee;
        }

        .f1-sidebar {
            width: 250px;
            background: #f8f9fa;
            border-right: 1px solid #ddd;
            padding: 15px;
            overflow-y: auto;
            flex-shrink: 0;
        }

        .f1-main {
            flex: 1;
            padding: 15px;
            overflow-y: auto;
            background: white;
        }

        .f1-category-item {
            padding: 8px 12px;
            margin-bottom: 4px;
            cursor: pointer;
            border-radius: 4px;
            display: flex;
            align-items: center;
            justify-content: space-between;
            color: #333;
            transition: all 0.2s;
        }

        .f1-category-item:hover {
            background: #e9ecef;
        }

        .f1-category-item.active {
            background: #007bff;
            color: white;
        }
        
        /* Highlight for the category the user is physically on, distinct from selection */
        .f1-category-item.current-context {
            border-left: 3px solid #28a745; /* Green indicator */
            padding-left: 9px; /* Adjust for border */
        }
        
        .f1-category-item.active.current-context {
            border-left-color: #fff; /* White indicator when active */
        }

        .f1-category-count {
            background: rgba(0,0,0,0.1);
            padding: 2px 6px;
            border-radius: 10px;
            font-size: 12px;
        }

        .f1-sheet-grid {
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
            gap: 10px;
        }

        .f1-sheet-card {
            padding: 15px;
            border: 1px solid #eee;
            border-radius: 6px;
            cursor: pointer;
            transition: all 0.2s;
            background: white;
        }

        .f1-sheet-card:hover {
            border-color: #007bff;
            box-shadow: 0 2px 5px rgba(0,0,0,0.05);
            transform: translateY(-1px);
        }

        .f1-sheet-name {
            font-weight: 500;
            margin-bottom: 5px;
            color: #333;
        }

        .f1-sheet-path {
            font-size: 12px;
            color: #666;
        }
        
        /* Mobile Responsive F1 */
        @media (max-width: 768px) {
            .f1-content {
                flex-direction: column;
            }

            .f1-sidebar {
                width: 100%;
                height: 150px;
                border-right: none;
                border-bottom: 1px solid #ddd;
            }

            .f1-category-list {
                display: flex;
                flex-wrap: wrap;
                gap: 5px;
            }

            .f1-category-item {
                flex: 0 0 auto;
                background: white;
                border: 1px solid #ddd;
            }
            
            .f1-sheet-grid {
                grid-template-columns: 1fr;
            }
            
            .f1-modal {
                height: 90vh;
                width: 95%;
            }
        }
        /* Override KaTeX default overflow — prevent scrollbars inside cells */
        .katex-display { overflow-x: visible !important; overflow-y: visible !important; }
        .katex-html { overflow-x: visible !important; }
    </style>
    <script>
        let tableData = ''' + json.dumps(data).replace('</', '<\\/') + ''';
        let currentSheet = parseInt(localStorage.getItem('staticExportActiveSheet')) || ''' + str(active_sheet) + ''';
        
        // Validate the sheet index
        if (currentSheet < 0 || currentSheet >= tableData.sheets.length) {
            currentSheet = ''' + str(active_sheet) + ''';
        }
        
        // Set currentCategory to match the active sheet's category
        let currentCategory = tableData.sheetCategories[currentSheet] || tableData.sheetCategories[String(currentSheet)] || null;

        // Toggle States
        let singleRowMode = localStorage.getItem('staticSingleRowMode') === 'true';
        let singleRowIndex = parseInt(localStorage.getItem(`staticSingleRowIndex_${currentSheet}`)) || 0;
        let tabsVisible = localStorage.getItem('staticTabsVisible') !== 'false';
        let toolbarVisible = localStorage.getItem('staticToolbarVisible') !== 'false';
        let subsheetsVisible = localStorage.getItem('staticSubsheetsVisible') !== 'false';

        function toggleSheetTabs() {
            tabsVisible = !tabsVisible;
            localStorage.setItem('staticTabsVisible', tabsVisible);
            const tabs = document.querySelector('.sheet-tabs');
            if (tabs) tabs.style.display = tabsVisible ? 'flex' : 'none';
        }

        function toggleToolbar() {
            toolbarVisible = !toolbarVisible;
            localStorage.setItem('staticToolbarVisible', toolbarVisible);
            const toolbar = document.getElementById('toolbar');
            if (toolbar) toolbar.style.display = toolbarVisible ? 'flex' : 'none';
        }

        function toggleSubsheetBar() {
            subsheetsVisible = !subsheetsVisible;
            localStorage.setItem('staticSubsheetsVisible', subsheetsVisible);
            const subbar = document.querySelector('.subsheet-bar');
            if (subbar) subbar.style.display = subsheetsVisible ? 'flex' : 'none';
        }

        function toggleSingleRowMode() {
            singleRowMode = !singleRowMode;
            localStorage.setItem('staticSingleRowMode', singleRowMode);
            renderTable();
            showToast(singleRowMode ? 'Single row view enabled' : 'Full table view enabled', 'info');
        }

        function prevSingleRow() {
            if (singleRowIndex > 0) {
                singleRowIndex--;
                localStorage.setItem(`staticSingleRowIndex_${currentSheet}`, singleRowIndex);
                renderTable();
            }
        }

        function nextSingleRow() {
            const sheet = tableData.sheets[currentSheet];
            if (singleRowIndex < sheet.rows.length - 1) {
                singleRowIndex++;
                localStorage.setItem(`staticSingleRowIndex_${currentSheet}`, singleRowIndex);
                renderTable();
            }
        }

        function updateSingleRowButtons() {
            const sheet = tableData.sheets[currentSheet];
            const prevBtn = document.getElementById('btnPrevRow');
            const nextBtn = document.getElementById('btnNextRow');
            const counter = document.getElementById('singleRowCounter');

            if (!singleRowMode) {
                if (prevBtn) prevBtn.disabled = true;
                if (nextBtn) nextBtn.disabled = true;
                if (counter) counter.style.display = 'none';
                return;
            }

            if (prevBtn) prevBtn.disabled = singleRowIndex <= 0;
            if (nextBtn) nextBtn.disabled = singleRowIndex >= sheet.rows.length - 1;
            
            if (counter) {
                counter.style.display = 'inline-flex';
                counter.textContent = `${singleRowIndex + 1}/${sheet.rows.length}`;
            }
        }

        function initializeCategories() {
            if (!tableData.categories) {
                tableData.categories = [];
            }
            if (!tableData.sheetCategories) {
                tableData.sheetCategories = {};
            }
        }

        function toggleSidebar() {
            const sidebar = document.getElementById('sidebar');
            const overlay = document.getElementById('sidebarOverlay');
            
            if (sidebar.classList.contains('show')) {
                sidebar.classList.remove('show');
                overlay.classList.remove('show');
            } else {
                sidebar.classList.add('show');
                overlay.classList.add('show');
            }
        }

        function renderSidebar() {
            const treeContainer = document.getElementById('sidebarTree');
            if (!treeContainer) return;

            treeContainer.innerHTML = '';

            // Group sheets by category
            const categoryMap = {};

            // Initialize categories
            if (tableData.categories) {
                tableData.categories.forEach(cat => {
                    categoryMap[cat] = [];
                });
            }
            // Ensure Uncategorized exists
            if (!categoryMap['Uncategorized']) {
                categoryMap['Uncategorized'] = [];
            }

            // Distribute sheets (only parent sheets, skip sub-sheets)
            tableData.sheets.forEach((sheet, index) => {
                if (sheet.parentSheet !== undefined && sheet.parentSheet !== null) {
                    return; // Skip sub-sheets
                }

                const catName = tableData.sheetCategories[index] || tableData.sheetCategories[String(index)] || 'Uncategorized';
                if (!categoryMap[catName]) categoryMap[catName] = [];
                categoryMap[catName].push({ ...sheet, originalIndex: index });
            });

            // Render Categories
            Object.keys(categoryMap).forEach(catName => {
                const sheets = categoryMap[catName];
                // Check if this category contains the current sheet
                const isCurrentCategory = sheets.some(s => s.originalIndex === currentSheet);

                const catDiv = document.createElement('div');
                catDiv.className = isCurrentCategory ? 'tree-category' : 'tree-category collapsed';

                const header = document.createElement('div');
                header.className = 'tree-category-header tree-item';
                header.onclick = (e) => {
                    // Toggle collapse and icon
                    catDiv.classList.toggle('collapsed');
                    const icon = header.querySelector('.tree-icon');
                    icon.textContent = catDiv.classList.contains('collapsed') ? '📁' : '📂';
                };

                const initialIcon = isCurrentCategory ? '📂' : '📁';

                header.innerHTML = `
                    <span class="tree-icon">${initialIcon}</span>
                    <span class="tree-label">${catName}</span>
                `;

                const content = document.createElement('div');
                content.className = 'tree-category-content';

                sheets.forEach((sheet, idx) => {
                    const isLast = idx === sheets.length - 1;
                    const sheetDiv = document.createElement('div');
                    sheetDiv.className = `tree-sheet tree-item ${sheet.originalIndex === currentSheet ? 'active' : ''} ${isLast ? 'last' : ''}`;
                    sheetDiv.onclick = () => {
                        switchSheet(sheet.originalIndex);
                        toggleSidebar();
                    };

                    sheetDiv.innerHTML = `
                        <span class="tree-icon">📄</span>
                        <span class="tree-label">${sheet.name}</span>
                    `;
                    content.appendChild(sheetDiv);
                });

                catDiv.appendChild(header);
                catDiv.appendChild(content);
                treeContainer.appendChild(catDiv);
            });

            // Update Header Info
            const currentSheetObj = tableData.sheets[currentSheet];
            if (currentSheetObj) {
                document.getElementById('currentSheetTitle').textContent = currentSheetObj.name;
                const currentCat = tableData.sheetCategories[currentSheet] || tableData.sheetCategories[String(currentSheet)] || 'Uncategorized';
                document.getElementById('currentCategoryTitle').textContent = currentCat;
            }
        }

        function switchSheet(index) {
            currentSheet = index;
            
            // Save to localStorage so it persists across refreshes
            localStorage.setItem('staticExportActiveSheet', index);
            renderSidebar();
            renderTable();
            
            // Apply font size scale after rendering
            setTimeout(() => {
                applyFontSizeScale();
            }, 0);
        }

        function toggleSubSheetDropdown(event) {
            const dropdown = document.getElementById('subSheetDropdown');
            const isVisible = dropdown.style.display === 'block';
            
            if (isVisible) {
                dropdown.style.display = 'none';
            } else {
                // Calculate flexible height
                const rect = dropdown.parentElement.getBoundingClientRect();
                const windowHeight = window.innerHeight;
                const topPos = rect.bottom;
                const availableHeight = windowHeight - topPos - 20;
                dropdown.style.maxHeight = availableHeight + 'px';
                
                renderSubSheetDropdown();
                dropdown.style.display = 'flex';
                
                // Set items container height for mobile scroll
                const searchWrapper = dropdown.querySelector('.subsheet-search-wrapper');
                const searchHeight = searchWrapper ? searchWrapper.offsetHeight : 40;
                const itemsContainer = dropdown.querySelector('.subsheet-items-container');
                if (itemsContainer) {
                    itemsContainer.style.maxHeight = (availableHeight - searchHeight - 10) + 'px';
                    itemsContainer.style.overflowY = 'auto';
                }
            }
        }

        function renderSubSheetDropdown() {
            const dropdown = document.getElementById('subSheetDropdown');
            if (!dropdown) return;
            
            dropdown.innerHTML = `
                <div class="subsheet-search-wrapper">
                    <input type="text" id="subsheetSearchInput" placeholder="Search subsheets..." autocomplete="off">
                </div>
                <div id="subsheetItemsContainer" class="subsheet-items-container"></div>
            `;

            const searchInput = document.getElementById('subsheetSearchInput');
            
            setTimeout(() => {
                searchInput.focus();
            }, 50);

            searchInput.oninput = (e) => {
                renderSubSheetList(e.target.value);
            };

            renderSubSheetList('');
        }

        function renderSubSheetList(filterText = '') {
            const container = document.getElementById('subsheetItemsContainer');
            if (!container) return;
            container.innerHTML = '';
            
            const currentSheetData = tableData.sheets[currentSheet];
            const parentIndex = (currentSheetData && currentSheetData.parentSheet !== undefined) ? currentSheetData.parentSheet : currentSheet;
            const parentSheet = tableData.sheets[parentIndex];
            
            if (!parentSheet) return;
            
            const filter = filterText.toLowerCase();
            
            // Show parent if matches filter
            if (parentSheet.name.toLowerCase().includes(filter)) {
                const parentItem = document.createElement('div');
                parentItem.className = `subsheet-dropdown-item ${currentSheet === parentIndex ? 'active' : ''}`;
                parentItem.textContent = '📂 ' + parentSheet.name;
                
                parentItem.onclick = () => {
                    switchSheet(parentIndex);
                    document.getElementById('subSheetDropdown').style.display = 'none';
                };
                
                container.appendChild(parentItem);
            }
            
            tableData.sheets.forEach((sheet, index) => {
                if (sheet.parentSheet === parentIndex) {
                    if (sheet.name.toLowerCase().includes(filter)) {
                        const item = document.createElement('div');
                        item.className = `subsheet-dropdown-item ${currentSheet === index ? 'active' : ''}`;
                        item.textContent = '📄 ' + sheet.name;
                        
                        item.onclick = () => {
                            switchSheet(index);
                            document.getElementById('subSheetDropdown').style.display = 'none';
                        };
                        
                        container.appendChild(item);
                    }
                }
            });

            if (container.children.length === 0) {
                const noResults = document.createElement('div');
                noResults.className = 'subsheet-dropdown-item';
                noResults.style.opacity = '0.5';
                noResults.style.fontStyle = 'italic';
                noResults.textContent = 'No results';
                container.appendChild(noResults);
            }
        }

        function renderTable() {
            const headerRow = document.getElementById('headerRow');
            const tableBody = document.getElementById('tableBody');

            headerRow.innerHTML = '';
            tableBody.innerHTML = '';

            const sheet = tableData.sheets[currentSheet];
            if (!sheet) return;

            // Add row number column
            const rowNumHeader = document.createElement('th');
            rowNumHeader.className = 'row-number';
            rowNumHeader.textContent = '#';
            headerRow.appendChild(rowNumHeader);

            // Render headers
            sheet.columns.forEach((col, index) => {
                const th = document.createElement('th');
                th.style.width = col.width + 'px';
                th.style.minWidth = col.width + 'px';
                th.style.maxWidth = col.width + 'px';
                th.style.backgroundColor = col.headerBgColor || col.color || '#f8f9fa';

                const headerCell = document.createElement('div');
                headerCell.className = 'header-cell';

                const columnName = document.createElement('span');
                columnName.className = 'column-name';
                columnName.textContent = col.name;
                columnName.style.color = col.headerTextColor || col.textColor || '#333333';
                columnName.style.fontWeight = (col.headerBold !== false) ? 'bold' : 'normal';
                columnName.style.fontStyle = col.headerItalic ? 'italic' : 'normal';

                if (col.headerCenter) {
                    columnName.style.textAlign = 'center';
                    columnName.style.flex = '1';
                }

                headerCell.appendChild(columnName);

                // Add toggle buttons to the first column
                if (index === 0) {
                    const toggleSpan = document.createElement('span');
                    toggleSpan.className = 'header-toggle-container';

                    const singleRowActive = singleRowMode;
                    const prevDisabled = !singleRowMode || singleRowIndex <= 0;
                    const nextDisabled = !singleRowMode || singleRowIndex >= (sheet?.rows?.length ?? 1) - 1;
                    
                    toggleSpan.innerHTML =
                        `<button onclick="(function(){const i=tableData.sheets.findIndex(s=>String(s.customIndex)==='20260520102127');if(i>=0)switchSheet(i);else showToast('Sheet not found','warning');})()" title="Go to Syllabus" class="btn-header-toggle btn-header-bookmark"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M3 2h7l3 3v9H3V2z"/><path d="M10 2v3h3"/><line x1="5" y1="7" x2="11" y2="7"/><line x1="5" y1="10" x2="11" y2="10"/></svg></button>` +
                        `<button onclick="toggleSheetTabs(); renderTable();" title="Toggle Sheet Tabs" class="btn-header-toggle ${tabsVisible ? 'active' : ''}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="1" y="5" width="14" height="9" rx="1"/><path d="M1 5h4V3a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg></button>` +
                        `<button onclick="toggleToolbar(); renderTable();" title="Toggle Toolbar" class="btn-header-toggle ${toolbarVisible ? 'active' : ''}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="1" y="3" width="14" height="2.5" rx="0.5"/><rect x="1" y="7" width="14" height="2.5" rx="0.5"/><rect x="1" y="11" width="14" height="2.5" rx="0.5"/></svg></button>` +
                        `<button onclick="toggleSubsheetBar(); renderTable();" title="Toggle Subsheet Bar" class="btn-header-toggle ${subsheetsVisible ? 'active' : ''}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M1 3h5l1.5 2H15v8H1z"/></svg></button>` +
                        `<button onclick="adjustFontSize(-1)" class="btn-header-toggle" title="Decrease font size" style="font-size:13px;width:20px;height:20px;">−</button>` +
                        `<span id="fontSizeDisplay" class="header-font-size-display">100%</span>` +
                        `<button onclick="adjustFontSize(1)" class="btn-header-toggle" title="Increase font size" style="font-size:13px;width:20px;height:20px;">+</button>` +
                        `<span class="header-toggle-group">` +
                        `<button onclick="prevSingleRow()" id="btnPrevRow" title="Previous Row" class="btn-header-toggle" ${prevDisabled ? 'disabled' : ''}><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 3L5 8l5 5"/></svg></button>` +
                        `<button onclick="toggleSingleRowMode()" id="btnSingleRowMode" title="Toggle Single Row View" class="btn-header-toggle ${singleRowActive ? 'active' : ''}" style="display: ${singleRowActive ? 'none' : 'inline-flex'};"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><rect x="1" y="6" width="14" height="4" rx="1"/><line x1="1" y1="3" x2="15" y2="3"/><line x1="1" y1="13" x2="15" y2="13"/></svg></button>` +
                        `<span id="singleRowCounter" class="single-row-counter" onclick="toggleSingleRowMode()" style="display: ${singleRowActive ? 'inline-flex' : 'none'};" title="Click to exit Single Row View">${singleRowIndex + 1}/${sheet?.rows?.length ?? 0}</span>` +
                        `<button onclick="nextSingleRow()" id="btnNextRow" title="Next Row" class="btn-header-toggle" ${nextDisabled ? 'disabled' : ''}><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 3l5 5-5 5"/></svg></button>` +
                        `</span>`;
                    headerCell.appendChild(toggleSpan);
                }

                th.appendChild(headerCell);
                headerRow.appendChild(th);
            });

            // Filter rows based on single row mode
            let rowsToRender = sheet.rows;
            let startRowIndex = 0;
            
            if (singleRowMode) {
                if (singleRowIndex < 0) singleRowIndex = 0;
                if (singleRowIndex >= sheet.rows.length) singleRowIndex = sheet.rows.length - 1;
                
                rowsToRender = [sheet.rows[singleRowIndex]];
                startRowIndex = singleRowIndex;
            }

            // Render rows
            rowsToRender.forEach((row, relativeIndex) => {
                const rowIndex = startRowIndex + relativeIndex;
                const tr = document.createElement('tr');

                // Row number
                const rowNumCell = document.createElement('td');
                rowNumCell.className = 'row-number';
                rowNumCell.textContent = rowIndex + 1;
                tr.appendChild(rowNumCell);

                // Data cells
                sheet.columns.forEach((col, colIndex) => {
                    const td = document.createElement('td');
                    td.style.width = col.width + 'px';
                    td.style.minWidth = col.width + 'px';
                    td.style.maxWidth = col.width + 'px';
                    td.style.backgroundColor = col.color;

                    const cellContent = document.createElement('div');
                    cellContent.className = 'cell-content';
                    
                    // Apply cell-specific styles
                    const cellStyle = (sheet.cellStyles || {})[`${rowIndex}-${colIndex}`] || {};

                    // Handle markdown formatting and newlines via shared static/markdown_parser.js
                    const cellValue = row[colIndex] || '';
                    const hasMarkdown = checkHasMarkdown(cellValue);
                    
                    if (cellStyle.standardMarkdown && window.marked) {
                        // Standard Markdown mode: render with marked.js (uses KaTeX for math)
                        cellContent.classList.add('standard-markdown-preview');
                        cellContent.style.whiteSpace = 'normal';
                        const markdownHtml = window.marked.parse(String(cellValue), { breaks: true, gfm: true });
                        cellContent.innerHTML = applyCustomColorSyntaxesForStandardMarkdown(markdownHtml);
                    } else if (hasMarkdown) {
                        // Apply custom markdown formatting
                        cellContent.innerHTML = parseMarkdown(cellValue, cellStyle);
                    } else if (cellValue.includes('\\n')) {
                        // Just handle newlines
                        cellContent.innerHTML = cellValue.replace(/\\n/g, '<br>');
                    } else {
                        cellContent.textContent = cellValue;
                    }

                    if (col.font && col.font !== '') {
                        cellContent.style.fontFamily = `'${col.font}', 'JetBrainsMono Nerd Font', monospace`;
                    }
                    
                    if (col.fontSize && col.fontSize !== '') {
                        cellContent.style.fontSize = col.fontSize + 'px';
                    }

                    if (cellStyle.bold) cellContent.style.fontWeight = 'bold';
                    if (cellStyle.italic) cellContent.style.fontStyle = 'italic';
                    if (cellStyle.center) cellContent.style.textAlign = 'center';
                    if (cellStyle.justify) cellContent.style.textAlign = 'justify';
                    if (cellStyle.complete) td.classList.add('cell-complete');
                    
                    // Handle borders properly
                    if (cellStyle.border === true) {
                        const borderWidth = cellStyle.borderWidth || '1px';
                        const borderStyle = cellStyle.borderStyle || 'solid';
                        const borderColor = cellStyle.borderColor || '#000000';
                        td.style.border = `${borderWidth} ${borderStyle} ${borderColor}`;
                    } else {
                        const gridColor = getComputedStyle(document.documentElement).getPropertyValue('--grid-line-color').trim() || '#dddddd';
                        td.style.border = `1px solid ${gridColor}`;
                    }
                    
                    if (cellStyle.bgColor) {
                        td.style.backgroundColor = cellStyle.bgColor;
                    }
                    if (cellStyle.textColor) {
                        cellContent.style.color = cellStyle.textColor;
                    }
                    if (cellStyle.fontSize) {
                        cellContent.style.fontSize = cellStyle.fontSize;
                    }

                    // Handle merged cells
                    const mergeInfo = (sheet.mergedCells || {})[`${rowIndex}-${colIndex}`];
                    if (mergeInfo) {
                        if (mergeInfo.hidden) {
                            td.style.display = 'none';
                            tr.appendChild(td);
                            return;
                        } else if (mergeInfo.colspan || mergeInfo.rowspan) {
                            td.colSpan = mergeInfo.colspan || 1;
                            td.rowSpan = mergeInfo.rowspan || 1;
                            td.classList.add('merged-cell');
                        }
                    }

                    td.appendChild(cellContent);
                    tr.appendChild(td);
                });

                tableBody.appendChild(tr);
            });
            applyFontSizeScale();
        }











        function searchTable() {
            const searchInput = document.getElementById('searchInput');
            // Use NFC normalization for better matching of Unicode characters (like Bengali)
            const searchTerm = searchInput.value.toLowerCase().trim().normalize('NFC');
            const table = document.getElementById('dataTable');
            const tbody = table.querySelector('tbody');
            const rows = tbody.querySelectorAll('tr');

            // Remove previous highlights
            document.querySelectorAll('.search-highlight').forEach(el => {
                el.classList.remove('search-highlight');
            });

            if (!searchTerm) {
                // Show all rows if search is empty
                rows.forEach(row => {
                    row.style.display = '';
                });
                return;
            }

            let foundCount = 0;

            rows.forEach(row => {
                const cells = row.querySelectorAll('td:not(.row-number)');
                let rowMatches = false;

                cells.forEach(cell => {
                    const cellContent = cell.querySelector('.cell-content');
                    if (cellContent) {
                        // Use NFC normalization for better matching of Unicode characters
                        const cellValue = cellContent.textContent.toLowerCase().normalize('NFC');
                        // Strip markdown for searching
                        const strippedValue = stripMarkdown(cellValue);

                        if (strippedValue.includes(searchTerm)) {
                            rowMatches = true;
                            cell.classList.add('search-highlight');
                        }
                    }
                });

                if (rowMatches) {
                    row.style.display = '';
                    foundCount++;
                } else {
                    row.style.display = 'none';
                }
            });
        }

        function clearSearch() {
            const searchInput = document.getElementById('searchInput');
            searchInput.value = '';
            searchTable(); // This will show all rows and remove highlights
        }

        function toggleRowWrap() {
            const wrapToggle = document.getElementById('wrapToggle');
            const table = document.getElementById('dataTable');
            
            if (wrapToggle.checked) {
                table.classList.add('wrap-enabled');
                localStorage.setItem('rowWrapEnabled', 'true');
                
                // Convert all text content to wrapped display
                const cells = table.querySelectorAll('td:not(.row-number) .cell-content');
                cells.forEach(cellContent => {
                    const text = cellContent.textContent || cellContent.innerHTML;
                    if (text && text.length > 0) {
                        // Check if content needs wrapping (longer than typical cell width)
                        const tempSpan = document.createElement('span');
                        tempSpan.style.visibility = 'hidden';
                        tempSpan.style.position = 'absolute';
                        tempSpan.style.whiteSpace = 'nowrap';
                        tempSpan.textContent = text;
                        document.body.appendChild(tempSpan);
                        
                        const textWidth = tempSpan.offsetWidth;
                        const cellWidth = cellContent.closest('td').offsetWidth;
                        
                        document.body.removeChild(tempSpan);
                        
                        if (textWidth > cellWidth - 20) { // 20px padding
                            cellContent.closest('tr').classList.add('has-wrapped-content');
                        }
                    }
                });
            } else {
                table.classList.remove('wrap-enabled');
                localStorage.setItem('rowWrapEnabled', 'false');
                
                // Remove wrapped content classes
                const rows = table.querySelectorAll('tr.has-wrapped-content');
                rows.forEach(row => row.classList.remove('has-wrapped-content'));
            }
        }

        // Keyboard shortcuts
        document.addEventListener('keydown', function(e) {
            // Ctrl+F or Cmd+F to focus search
            if ((e.ctrlKey || e.metaKey) && e.key === 'f') {
                e.preventDefault();
                const searchInput = document.getElementById('searchInput');
                if (searchInput) {
                    searchInput.focus();
                    searchInput.select();
                }
            }
            
        // Escape to clear search
        if (e.key === 'Escape' && document.activeElement.id === 'searchInput') {
            clearSearch();
        }
    });



        function renderMarkdownLink(url, text) {
            const safeUrl = escapeHtml(url);
            if (/^file:\\/\\//i.test(url)) {
                return `
                    <span class="file-link-wrap" contenteditable="false">
                        <a href="${safeUrl}" target="_blank" rel="noopener noreferrer" contenteditable="false">${text}</a>
                        <button type="button" class="file-link-open-btn" data-file-url="${encodeURIComponent(url)}" contenteditable="false">Open</button>
                    </span>
                `;
            }
            return `<a href="${safeUrl}" target="_blank" rel="noopener noreferrer">${text}</a>`;
        }

        const copyTextToClipboard = async (text) => {
            if (navigator.clipboard && navigator.clipboard.writeText) {
                await navigator.clipboard.writeText(text);
                return true;
            }

            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.setAttribute('readonly', 'readonly');
            textarea.style.position = 'fixed';
            textarea.style.left = '-9999px';
            document.body.appendChild(textarea);
            textarea.select();
            document.execCommand('copy');
            textarea.remove();
            return true;
        };

        // Close dropdown when clicking outside
        document.addEventListener('click', function(event) {
            // Handle internal sheet navigation links
            const link = event.target.closest('a.sheet-link');
            if (link) {
                event.preventDefault();
                const sheetIndex = link.dataset.sheetIndex;
                const sheetName = link.dataset.sheetName;
                let idx = -1;
                if (sheetIndex !== undefined) {
                    idx = parseInt(sheetIndex);
                } else if (sheetName) {
                    idx = tableData.sheets.findIndex(s => s.name.trim() === sheetName.trim());
                }
                if (!isNaN(idx) && idx !== -1) {
                    switchSheet(idx);
                }
                return;
            }

            // Close dropdowns when clicking outside
            if (event.target && event.target.closest) {
                const sheetInfo = event.target.closest('.current-sheet-info');
                const subsheetDropdown = document.getElementById('subSheetDropdown');
                if (!sheetInfo && subsheetDropdown) {
                    subsheetDropdown.style.display = 'none';
                }
            }

            const sidebar = document.getElementById('sidebar');
            const btnMenu = document.querySelector('.btn-menu');
            if (sidebar && sidebar.classList.contains('show') && !sidebar.contains(event.target) && !btnMenu.contains(event.target)) {
                toggleSidebar();
            }

            // Toggle correct answer on click
            if (event.target.classList.contains('correct-answer')) {
                event.target.classList.toggle('revealed');
            }
        });

        function toggleRowNumbers() {
            const rowToggle = document.getElementById('rowToggle');
            const table = document.getElementById('dataTable');

            if (rowToggle.checked) {
                table.classList.remove('hide-row-numbers');
                localStorage.setItem('rowNumbersVisible', 'true');
            } else {
                table.classList.add('hide-row-numbers');
                localStorage.setItem('rowNumbersVisible', 'false');
            }
        }

        let fontSizeScale = parseFloat(localStorage.getItem('fontSizeScale')) || 1.0;

        function adjustFontSize(delta) {
            fontSizeScale += delta * 0.1;
            fontSizeScale = Math.max(0.5, Math.min(2.0, fontSizeScale)); // Limit between 50% and 200%
            
            localStorage.setItem('fontSizeScale', fontSizeScale);
            
            // Update display
            document.getElementById('fontSizeDisplay').textContent = Math.round(fontSizeScale * 100) + '%';
            
            // Apply to all cell content
            const cells = document.querySelectorAll('.cell-content');
            cells.forEach(cell => {
                const currentFontSize = parseFloat(window.getComputedStyle(cell).fontSize);
                const baseFontSize = currentFontSize / (parseFloat(cell.dataset.fontScale) || 1.0);
                cell.style.fontSize = (baseFontSize * fontSizeScale) + 'px';
                cell.dataset.fontScale = fontSizeScale;
            });
        }

        function applyFontSizeScale() {
            const cells = document.querySelectorAll('.cell-content');
            cells.forEach(cell => {
                const currentFontSize = parseFloat(window.getComputedStyle(cell).fontSize);
                if (currentFontSize && fontSizeScale !== 1.0) {
                    cell.style.fontSize = (currentFontSize * fontSizeScale) + 'px';
                    cell.dataset.fontScale = fontSizeScale;
                }
            });
            document.getElementById('fontSizeDisplay').textContent = Math.round(fontSizeScale * 100) + '%';
        }

        function toggleCollapsible(id) {
            const element = document.getElementById(id);
            if (element) {
                if (element.style.display === 'none') {
                    element.style.display = 'inline';
                } else {
                    element.style.display = 'none';
                }
            }
        }

        function drawWordConnectors(container) {
            if (!container) return;
            
            container.querySelectorAll('.word-connector-line').forEach(el => el.remove());
            
            const connectorGroups = {};
            container.querySelectorAll('.word-connector').forEach(connector => {
                const connId = connector.dataset.connId;
                if (!connectorGroups[connId]) {
                    connectorGroups[connId] = [];
                }
                connectorGroups[connId].push(connector);
            });
            
            Object.entries(connectorGroups).forEach(([connId, connectors]) => {
                if (connectors.length < 2) return;
                
                connectors.sort((a, b) => {
                    const rectA = a.getBoundingClientRect();
                    const rectB = b.getBoundingClientRect();
                    return rectA.left - rectB.left;
                });
                
                const color = connectors[0].dataset.connColor;
                
                for (let i = 0; i < connectors.length - 1; i++) {
                    const start = connectors[i];
                    const end = connectors[i + 1];
                    
                    // Get bounding rectangles
                    const startRect = start.getBoundingClientRect();
                    const endRect = end.getBoundingClientRect();
                    const containerRect = container.getBoundingClientRect();
                    
                    // Calculate positions relative to container
                    const startX = startRect.left - containerRect.left + startRect.width / 2;
                    const endX = endRect.left - containerRect.left + endRect.width / 2;
                    const y = startRect.bottom - containerRect.top + 2;
                    
                    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
                    svg.classList.add('word-connector-line');
                    svg.style.left = (Math.min(startX, endX) - 3) + 'px';
                    svg.style.top = y + 'px';
                    svg.style.width = (Math.abs(endX - startX) + 6) + 'px';
                    svg.style.height = '12px';
                    svg.style.position = 'absolute';
                    svg.style.overflow = 'visible';
                    
                    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
                    const width = Math.abs(endX - startX);
                    // Draw U-shape with arrow tips at top of both verticals (offset by 3 for padding)
                    const d = `M 3,9 L 3,2 M 3,9 L ${width+3},9 M ${width+3},9 L ${width+3},2 M 1.5,4 L 3,2 L 4.5,4 M ${width+1.5},4 L ${width+3},2 L ${width+4.5},4`;
                    path.setAttribute('d', d);
                    path.setAttribute('stroke', color);
                    path.setAttribute('stroke-width', '2');
                    path.setAttribute('fill', 'none');
                    path.setAttribute('stroke-linecap', 'round');
                    path.setAttribute('stroke-linejoin', 'round');
                    
                    svg.appendChild(path);
                    container.appendChild(svg);
                }
            });
        }

        function toggleAllCollapsibles() {
            const collapsibles = document.querySelectorAll('.collapsible-content');
            const correctAnswers = document.querySelectorAll('.correct-answer');
            if (collapsibles.length === 0 && correctAnswers.length === 0) {
                alert('No hidden content found');
                return;
            }

            // Check if any are visible/revealed
            const anyVisible = Array.from(collapsibles).some(el => el.style.display !== 'none') ||
                Array.from(correctAnswers).some(el => el.classList.contains('revealed'));

            // Toggle all to opposite state
            collapsibles.forEach(el => {
                el.style.display = anyVisible ? 'none' : 'inline';
            });
            correctAnswers.forEach(el => {
                if (anyVisible) {
                    el.classList.remove('revealed');
                } else {
                    el.classList.add('revealed');
                }
            });
        }

        function openSettings() {
            const modal = document.getElementById('settingsModal');
            modal.style.display = 'flex';
            
            // Load current grid line color
            const savedColor = localStorage.getItem('gridLineColor') || '#dddddd';
            document.getElementById('gridLineColor').value = savedColor;
            document.getElementById('gridLineColorText').value = savedColor.substring(1).toUpperCase();
        }

        function closeSettings() {
            const modal = document.getElementById('settingsModal');
            modal.style.display = 'none';
        }

        function showMarkdownGuide() {
            closeSettings();
            const modal = document.getElementById('markdownGuideModal');
            if (modal) {
                modal.style.display = 'block';
            }
        }

        function closeMarkdownGuide() {
            const modal = document.getElementById('markdownGuideModal');
            if (modal) {
                modal.style.display = 'none';
            }
        }

        function syncGridLineColor(value) {
            // Handle input with or without # prefix
            let colorValue = value;
            if (!colorValue.startsWith('#')) {
                colorValue = '#' + colorValue;
            }

            // Validate hex color
            if (/^#[0-9A-Fa-f]{6}$/.test(colorValue) || /^#[0-9A-Fa-f]{3}$/.test(colorValue)) {
                document.getElementById('gridLineColor').value = colorValue;
                document.getElementById('gridLineColorText').value = colorValue.substring(1).toUpperCase();
                applyGridLineColor(colorValue);
            }
        }

        function applyGridLineColor(color) {
            // Apply the color to CSS variables
            document.documentElement.style.setProperty('--grid-line-color', color);
            localStorage.setItem('gridLineColor', color);
            
            // Re-render table to apply new color
            renderTable();
        }

        function resetGridLineColor() {
            const defaultColor = '#dddddd';
            document.getElementById('gridLineColor').value = defaultColor;
            document.getElementById('gridLineColorText').value = defaultColor.substring(1).toUpperCase();
            applyGridLineColor(defaultColor);
        }

        // Close modal when clicking outside
        window.onclick = function(event) {
            const modal = document.getElementById('settingsModal');
            if (event.target === modal) {
                closeSettings();
            }
        }

        // ==================== F1 NAVIGATION ====================
        let selectedF1Category = null;
        let f1ModalState = {
            initialized: false,
            lastSelectedCategory: null, // What the user explicitly clicked
            currentSheetCategory: null // Where the user is currently at
        };

        function openF1Modal() {
            const modal = document.getElementById('f1Modal');
            if (modal) {
                modal.style.display = 'flex';
                
                // Determine initial category state
                const currentSheetCat = tableData.sheetCategories[currentSheet] || tableData.sheetCategories[String(currentSheet)] || 'Uncategorized';
                f1ModalState.currentSheetCategory = currentSheetCat;

                // Priority for selection:
                // 1. If we have a saved last selection, use that (persistence)
                // 2. Else, default to the current sheet's category
                if (!f1ModalState.initialized) {
                    selectedF1Category = currentSheetCat;
                    f1ModalState.lastSelectedCategory = currentSheetCat;
                    f1ModalState.initialized = true;
                } else if (f1ModalState.lastSelectedCategory !== undefined) {
                    selectedF1Category = f1ModalState.lastSelectedCategory;
                }

                populateF1Categories();
                selectF1Category(selectedF1Category, false); // false = don't overwrite lastSelected if just opening
                
                // Close sidebar if open (for mobile)
                const sidebar = document.getElementById('sidebar');
                if (sidebar && sidebar.classList.contains('show')) {
                    toggleSidebar();
                }
            }
        }

        function closeF1Modal() {
            const modal = document.getElementById('f1Modal');
            if (modal) {
                modal.style.display = 'none';
            }
        }

        function populateF1Categories() {
            const list = document.getElementById('f1CategoryList');
            if (!list) return;

            list.innerHTML = '';

            // Group sheets by category
            const categoryMap = { 'Uncategorized': [] };
            if (tableData.categories) {
                tableData.categories.forEach(cat => categoryMap[cat] = []);
            }

            tableData.sheets.forEach((sheet, index) => {
                const cat = tableData.sheetCategories[index] || tableData.sheetCategories[String(index)] || 'Uncategorized';
                if (!categoryMap[cat]) categoryMap[cat] = [];
                categoryMap[cat].push(sheet);
            });

            // All Categories Item
            const allItem = document.createElement('div');
            allItem.className = 'f1-category-item' + (selectedF1Category === null ? ' active' : '');
            allItem.innerHTML = `
                <span>All Sheets</span>
                <span class="f1-category-count">${tableData.sheets.length}</span>
            `;
            allItem.onclick = () => selectF1Category(null);
            list.appendChild(allItem);

            // Other Categories
            Object.keys(categoryMap).forEach(cat => {
                const count = categoryMap[cat].length;
                if (count === 0 && cat !== 'Uncategorized') return;

                const item = document.createElement('div');
                item.className = 'f1-category-item' + (selectedF1Category === cat ? ' active' : '');
                
                // Highlight if this is the category of the currently open sheet
                if (cat === f1ModalState.currentSheetCategory) {
                    item.classList.add('current-context');
                }

                item.innerHTML = `
                    <span>${cat}</span>
                    <span class="f1-category-count">${count}</span>
                `;
                item.onclick = () => selectF1Category(cat, true);
                list.appendChild(item);
            });
        }

        function selectF1Category(category, userInteraction = true) {
            selectedF1Category = category;
            if (userInteraction) {
                f1ModalState.lastSelectedCategory = category;
            }
            
            // Update UI highlight
            const items = document.querySelectorAll('.f1-category-item');
            items.forEach(item => {
                const name = item.querySelector('span').textContent;
                
                // Reset active state
                item.classList.remove('active');
                
                if (category === null && name === 'All Sheets') {
                    item.classList.add('active');
                } else if (category === name) {
                    item.classList.add('active');
                }
            });

            renderF1SheetList();
        }

        function renderF1SheetList() {
            const container = document.getElementById('f1SheetList');
            if (!container) return;

            container.innerHTML = '';
            const grid = document.createElement('div');
            grid.className = 'f1-sheet-grid';

            tableData.sheets.forEach((sheet, index) => {
                // Filter by category
                const sheetCat = tableData.sheetCategories[index] || tableData.sheetCategories[String(index)] || 'Uncategorized';
                if (selectedF1Category !== null && sheetCat !== selectedF1Category) {
                    return;
                }

                const card = document.createElement('div');
                card.className = 'f1-sheet-card';
                card.onclick = () => {
                    switchSheet(index);
                    closeF1Modal();
                };

                const nickname = sheet.nickname ? ` (${sheet.nickname})` : '';
                
                card.innerHTML = `
                    <div class="f1-sheet-name">📄 ${sheet.name}${nickname}</div>
                    <div class="f1-sheet-path">${sheetCat}</div>
                `;
                grid.appendChild(card);
            });

            if (grid.children.length === 0) {
                container.innerHTML = '<div style="padding: 20px; text-align: center; color: #666;">No sheets found in this category</div>';
            } else {
                container.appendChild(grid);
            }
        }

        // Add keyboard listener for F1
        document.addEventListener('keydown', function(e) {
            if (e.key === 'F1') {
                e.preventDefault();
                const modal = document.getElementById('f1Modal');
                if (modal.style.display === 'flex') {
                    closeF1Modal();
                } else {
                    openF1Modal();
                }
            }
        });

        // ==================== CUSTOM COLOR SYNTAX ====================
        let customColorSyntaxes = ''' + json.dumps(custom_syntaxes).replace('</', '<\\/') + ''';

        function loadCustomColorSyntaxes() {
            // Syntaxes are embedded from JSON file during export
        }

''' + markdown_parser_js + '''

        function copySheetContent() {
            try {
                const sheet = tableData.sheets[currentSheet];
                if (!sheet || !sheet.rows || sheet.rows.length === 0) {
                    alert("Sheet is empty");
                    return;
                }

                let allCells = [];

                sheet.rows.forEach(row => {
                    row.forEach((cellValue) => {
                        if (cellValue !== null && cellValue !== undefined && cellValue !== '') {
                            const strValue = String(cellValue).trim();
                            if (strValue) {
                                allCells.push(strValue);
                            }
                        }
                    });
                });

                const finalText = allCells.join('\\n-----\\n\\n');

                if (!finalText) {
                    alert("No content to copy");
                    return;
                }

                if (navigator.clipboard && navigator.clipboard.writeText) {
                    navigator.clipboard.writeText(finalText).then(() => {
                        alert("Sheet content copied to clipboard!");
                    }).catch(err => {
                        console.error("Clipboard error:", err);
                        copyToClipboardFallback(finalText);
                    });
                } else {
                    copyToClipboardFallback(finalText);
                }
            } catch (e) {
                console.error("Error copying content:", e);
                alert("Error copying content");
            }
        }

        function copyToClipboardFallback(text) {
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            textarea.style.left = '-9999px';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                alert("Sheet content copied to clipboard!");
            } catch (err) {
                alert("Failed to copy content");
            }
            document.body.removeChild(textarea);
        }

        // Initialize on load
        function showToast(message, type = 'success') {
            const toast = document.createElement('div');
            toast.className = `toast ${type}`;
            toast.textContent = message;
            document.body.appendChild(toast);
            
            setTimeout(() => {
                toast.classList.add('show');
            }, 10);
            
            setTimeout(() => {
                toast.classList.remove('show');
                setTimeout(() => {
                    document.body.removeChild(toast);
                }, 300);
            }, 3000);
        }

        window.onload = function() {
            loadCustomColorSyntaxes();
            // Apply saved grid line color
            const savedGridColor = localStorage.getItem('gridLineColor') || '#dddddd';
            document.documentElement.style.setProperty('--grid-line-color', savedGridColor);
            
            // Apply visibility states
            const tabs = document.querySelector('.sheet-tabs');
            if (tabs) tabs.style.display = tabsVisible ? 'flex' : 'none';

            const toolbar = document.getElementById('toolbar');
            if (toolbar) toolbar.style.display = toolbarVisible ? 'flex' : 'none';
            
            const subbar = document.querySelector('.subsheet-bar');
            if (subbar) subbar.style.display = subsheetsVisible ? 'flex' : 'none';

            initializeCategories();
            renderSidebar();
            renderTable();
            
            // Draw word connectors after table is rendered
            setTimeout(() => {
                // For static export, draw connectors on the table cells directly
                const table = document.getElementById('dataTable');
                if (table) {
                    table.querySelectorAll('td:not(.row-number)').forEach(cell => {
                        const cellContent = cell.querySelector('.cell-content');
                        if (cellContent && cellContent.querySelector('.word-connector')) {
                            drawWordConnectors(cellContent);
                        }
                    });
                }
            }, 500);
            
            // Restore wrap toggle state
            const wrapEnabled = localStorage.getItem('rowWrapEnabled') !== 'false'; // Default true
            const wrapToggle = document.getElementById('wrapToggle');
            if (wrapToggle) {
                wrapToggle.checked = wrapEnabled;
                if (wrapEnabled) {
                    document.getElementById('dataTable').classList.add('wrap-enabled');
                }
            }
            
            // Restore row numbers toggle state
            const rowNumbersVisible = localStorage.getItem('rowNumbersVisible') === 'true'; // Default false
            const rowToggle = document.getElementById('rowToggle');
            if (rowToggle) {
                rowToggle.checked = rowNumbersVisible;
                if (!rowNumbersVisible) {
                    document.getElementById('dataTable').classList.add('hide-row-numbers');
                }
            }
            
            // Font size scale is applied via renderTable after data loads
        };
    </script>
    <!-- marked.js for Standard Markdown cells -->
    <script src="https://cdn.jsdelivr.net/npm/marked@12/marked.min.js"></script>
    <script>
        // Configure marked.js with KaTeX math extensions ($$...$$ and $...$)
        document.addEventListener('DOMContentLoaded', () => {
            if (!window.marked || !window.katex) return;
            window.marked.use({
                extensions: [
                    {
                        name: 'mathDisplay',
                        level: 'block',
                        start(src) { return src.indexOf('$$'); },
                        tokenizer(src) {
                            const match = src.match(/^\\$\\$([\\s\\S]+?)\\$\\$/);
                            if (match) return { type: 'mathDisplay', raw: match[0], math: match[1].trim() };
                        },
                        renderer(token) {
                            try {
                                return '<div class="katex-display">' +
                                    window.katex.renderToString(token.math, { throwOnError: false, displayMode: true }) +
                                    '</div>';
                            } catch(e) { return '<div class="katex-display">' + token.math + '</div>'; }
                        }
                    },
                    {
                        name: 'mathInline',
                        level: 'inline',
                        start(src) { return src.indexOf('$'); },
                        tokenizer(src) {
                            const match = src.match(/^\\$(?!\\$)((?:[^$]|\\\\\\$)+?)\\$/);
                            if (match) return { type: 'mathInline', raw: match[0], math: match[1].trim() };
                        },
                        renderer(token) {
                            try {
                                return window.katex.renderToString(token.math, { throwOnError: false, displayMode: false });
                            } catch(e) { return '$' + token.math + '$'; }
                        }
                    }
                ]
            });
        });
    </script>
</head>
<body>
    <!-- Sidebar Navigation -->
    <div id="sidebarOverlay" class="sidebar-overlay" onclick="toggleSidebar()"></div>
    <div id="sidebar" class="sidebar">
        <div id="sidebarTree" class="sidebar-tree">
            <!-- Tree content will be rendered here -->
        </div>
    </div>

    <div class="container">
        <!-- Main Header with Sheet Info -->
        <div class="main-header">
            <button class="btn-menu" onclick="toggleSidebar()" title="Open Navigation">☰</button>
            <div class="current-sheet-info">
                <div onclick="toggleSubSheetDropdown()" style="cursor: pointer;" title="Click to see all sub-sheets">
                    <span id="currentSheetTitle" class="current-sheet-title">Sheet1</span>
                    <span class="header-separator">•</span>
                    <span id="currentCategoryTitle" class="current-category-title">Uncategorized</span>
                </div>
                <div id="subSheetDropdown" class="subsheet-dropdown-menu"></div>
            </div>
        </div>

        <div class="sheet-tabs">
            <div class="search-box">
                <input type="text" id="searchInput" placeholder="Search..." onkeyup="searchTable()" title="Search in all cells">
                <button onclick="clearSearch()" class="btn-clear-search" title="Clear search">×</button>
            </div>

            <div class="button-group" id="toolbar">
                <label class="btn-icon-toggle" title="Enable text wrapping - Press Enter for new lines">
                    <input type="checkbox" id="wrapToggle" onchange="toggleRowWrap()">
                    <span>↩️</span>
                </label>
                
                <label class="btn-icon-toggle" title="Show or hide row numbers">
                    <input type="checkbox" id="rowToggle" onchange="toggleRowNumbers()" checked>
                    <span>#️⃣</span>
                </label>

                <button onclick="toggleAllCollapsibles()" class="btn-icon-toggle" title="Show/hide all collapsible text">
                    <span>👁️</span>
                </button>

                <button onclick="copySheetContent()" class="btn-icon-toggle" id="btnCopyContent" title="Copy Current Sheet Content">
                    <span>📋</span>
                </button>
            </div>



            <button onclick="openSettings()" class="btn-icon-toggle" title="Settings" style="margin-left: 5px;">
                <span>⚙️</span>
            </button>
            <button onclick="openF1Modal()" class="btn-icon-toggle" title="Quick Navigation (F1)" style="margin-left: 5px;">
                <span>🔍</span>
            </button>
        </div>

        <!-- Sub-Sheet Navigation (Deprecated in static export) -->
        <div class="subsheet-bar" id="subsheetBar" style="display: none;"></div>

        <div class="table-container">
            <table id="dataTable">
                <thead id="tableHead">
                    <tr id="headerRow"></tr>
                </thead>
                <tbody id="tableBody"></tbody>
            </table>
        </div>
    </div>

    <!-- Settings Modal -->
    <div id="settingsModal" class="modal" style="display: none;">
        <div class="modal-content settings-modal">
            <div class="modal-header">
                <h2>Settings</h2>
                <span class="close" onclick="closeSettings()">&times;</span>
            </div>
            <div class="settings-content">
        <div class="settings-section">
                    <h3 class="settings-section-title">📚 Help & Documentation</h3>
                    <button class="btn-reset" style="width: 100%; padding: 10px; font-size: 14px; margin-top: 5px;" onclick="showMarkdownGuide()">
                        📝 View Markdown Guide
                    </button>
                </div>

                <div class="settings-section">
                    <h3 class="settings-section-title">🎨 Appearance</h3>
'''

    # Add the Markdown Guide Modal HTML
    html_content += '''
    <!-- Markdown Guide Modal -->
    <div id="markdownGuideModal" class="modal" style="display: none;">
        <div class="modal-content" style="max-width: 700px;">
            <div class="modal-header">
                <h2>Markdown Formatting Guide</h2>
                <span class="close" onclick="closeMarkdownGuide()">&times;</span>
            </div>
            <div style="padding: 24px; max-height: 70vh; overflow-y: auto;">
                <div style="margin-bottom: 20px;">
                    <h3 style="color: #007bff; margin-bottom: 10px;">Internal Navigation</h3>
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa; font-size: 11px;">
                                [[S:Name:Label]]</td>
                            <td style="padding: 8px;"><a href="#" class="sheet-link" style="color: #007bff;">Label</a></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa; font-size: 11px;">
                                [[I:0:Label]]</td>
                            <td style="padding: 8px;"><a href="#" class="sheet-link" style="color: #007bff;">Label</a></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa; font-size: 11px;">
                                [[TOC]]</td>
                            <td style="padding: 8px;">
                                <div style="font-size: 0.85em; border-left: 3px solid #007bff; padding: 5px 10px; background: #f0f7ff;">
                                    <strong>Table of Contents</strong><br>
                                    📄 Sheet 1<br>
                                    📄 Sheet 2
                                </div>
                            </td>
                        </tr>
                    </table>
                    <p style="font-size: 12px; color: #666; margin-top: 5px;">
                        Use <code>[[S:name]]</code> or <code>[[S:name:label]]</code> to link by name.<br>
                        Use <code>[[I:index]]</code> or <code>[[I:index:label]]</code> to link by index.<br>
                        Use <code>[[TOC]]</code> to generate a complete list of all sheets.<br>
                        <strong>Note:</strong> Navigation works seamlessly in this exported file too.<br>
                        <strong>Tip:</strong> Sheet links have no underline by default - use your own underline syntax if needed.
                    </p>
                </div>
                
                <div style="margin-bottom: 20px;">
                    <h3 style="color: #007bff; margin-bottom: 10px;">Text Formatting</h3>
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa;">**bold text**</td>
                            <td style="padding: 8px;"><strong>bold text</strong></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa;">@@italic text@@</td>
                            <td style="padding: 8px;"><em>italic text</em></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa;">__underline__</td>
                            <td style="padding: 8px;"><u>underline</u></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa;">==highlight==</td>
                            <td style="padding: 8px;"><mark>highlight</mark></td>
                        </tr>
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa;">~~strikethrough~~</td>
                            <td style="padding: 8px;"><del>strikethrough</del></td>
                        </tr>
                    </table>
                </div>
                
                <div style="margin-bottom: 20px;">
                    <h3 style="color: #007bff; margin-bottom: 10px;">Images</h3>
                    <table style="width: 100%; border-collapse: collapse;">
                        <tr style="border-bottom: 1px solid #ddd;">
                            <td style="padding: 8px; font-family: monospace; background: #f8f9fa; font-size: 11px;">
                                ![alt text](url)</td>
                            <td style="padding: 8px;">Displays image with alt text</td>
                        </tr>
                    </table>
                </div>
            </div>
            <div class="modal-header" style="justify-content: center; padding: 10px; border-top: 1px solid #ddd; border-bottom: none;">
                <button class="btn-reset" onclick="closeMarkdownGuide()">Close</button>
            </div>
        </div>
    </div>
'''

    # Continue building HTML
    html_content += '''
                    <div class="settings-item">
                        <div class="settings-item-header">
                            <label for="gridLineColor" class="settings-label">Grid Line Color</label>
                            <button class="btn-reset" onclick="resetGridLineColor()">Reset to Default</button>
                        </div>
                        <div class="color-picker-group">
                            <div class="color-picker-wrapper">
                                <input type="color" id="gridLineColor" value="#dddddd" oninput="syncGridLineColor(this.value)">
                                <span class="color-picker-label">Pick Color</span>
                            </div>
                            <div class="color-input-wrapper">
                                <span class="color-input-prefix">#</span>
                                <input type="text" id="gridLineColorText" value="DDDDDD" maxlength="6" placeholder="DDDDDD" oninput="syncGridLineColor('#' + this.value)">
                            </div>
                        </div>
                        <p class="settings-description">Customize the color of table borders and cell separators</p>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- F1 Navigation Modal -->
    <div id="f1Modal" class="modal" style="display: none;">
        <div class="modal-content f1-modal">
            <div class="modal-header">
                <h2>Quick Navigation</h2>
                <span class="close" onclick="closeF1Modal()">&times;</span>
            </div>
            <div class="f1-content">
                <div class="f1-sidebar">
                    <h3>Categories</h3>
                    <div id="f1CategoryList" class="f1-category-list"></div>
                </div>
                <div class="f1-main">
                    <h3>Sheets</h3>
                    <div id="f1SheetList" class="f1-sheet-list"></div>
                </div>
            </div>
        </div>
    </div>
</body>
</html>'''

    return html_content

def export_to_static():
    """Main export function"""
    try:
        # Check if data file exists
        if not os.path.exists(DATA_FILE):
            print(f"ERROR: Data file not found: {DATA_FILE}")
            return False
        
        # Load data
        data = load_data()
        print(f"Loaded data with {len(data.get('sheets', []))} sheets")
        
        # Load custom syntaxes
        custom_syntaxes = load_custom_syntaxes()
        print(f"Loaded {len(custom_syntaxes)} custom color syntaxes")
        
        # Generate HTML
        html_content = generate_static_html(data, custom_syntaxes)
        
        # Ensure output directory exists
        output_dir = os.path.dirname(OUTPUT_FILE)
        print(f"Creating output directory: {output_dir}")
        os.makedirs(output_dir, exist_ok=True)
        
        # Write HTML file
        print(f"Writing HTML file to: {OUTPUT_FILE}")
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        # Verify file was created
        if os.path.exists(OUTPUT_FILE):
            file_size = os.path.getsize(OUTPUT_FILE)
            print(f"Static HTML exported successfully!")
            print(f"   File: {OUTPUT_FILE}")
            print(f"   Size: {file_size:,} bytes")
            return True
        else:
            print(f"ERROR: File was not created: {OUTPUT_FILE}")
            return False
        
    except Exception as e:
        import traceback
        print(f"ERROR: Error exporting static HTML: {e}")
        print(f"Traceback: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    export_to_static()
