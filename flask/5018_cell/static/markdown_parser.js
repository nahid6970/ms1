// Shared Markdown parser, detector, and stripper for both the Flask app
// and standalone static HTML exports (embedded directly by export_static.py).

const MD_COLOR_MAP = {
    'R': '#ff0000', 'G': '#00ff00', 'B': '#0000ff', 'Y': '#ffff00',
    'O': '#ff8800', 'P': '#ff00ff', 'C': '#00ffff', 'W': '#ffffff',
    'K': '#000000', 'GR': '#808080'
};

const MD_CONNECTOR_COLORS = ['#007bff', '#dc3545', '#28a745', '#fd7e14', '#6f42c1', '#20c997', '#e83e8c', '#17a2b8'];

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function getCustomSyntaxList() {
    return typeof customColorSyntaxes !== 'undefined' && Array.isArray(customColorSyntaxes)
        ? customColorSyntaxes
        : [];
}

function getCustomSyntaxParts(syntax) {
    const prefix = syntax?.type === 'prefixSuffix' ? (syntax.prefix || '') : (syntax?.marker || '');
    const suffix = syntax?.type === 'prefixSuffix' ? (syntax.suffix || '') : (syntax?.marker || '');
    return { prefix, suffix };
}

function getCustomSyntaxCodeStyle(syntax) {
    if (!syntax?.codeStyle) return '';
    return ` font-family: 'JetBrains Mono', Vrinda, 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; border: 1px solid rgba(0, 0, 0, 0.22); border-radius: 4px; padding: 2px 5px; font-size: ${syntax.fontSize || 0.9}em;`;
}

function getSyntaxPairRegex(prefix, suffix, contentPattern = '(.+?)', htmlEscaped = false) {
    prefix = htmlEscaped ? escapeHtml(prefix || '') : (prefix || '');
    suffix = htmlEscaped ? escapeHtml(suffix || '') : (suffix || '');
    if (!prefix || !suffix) return null;
    const escapeRegex = value => value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return new RegExp(escapeRegex(prefix) + contentPattern + escapeRegex(suffix), 'g');
}

function getCustomSyntaxRegex(syntax, contentPattern = '(.+?)', htmlEscaped = false) {
    const parts = getCustomSyntaxParts(syntax);
    return getSyntaxPairRegex(parts.prefix, parts.suffix, contentPattern, htmlEscaped);
}

function getCustomSyntaxTemplate(syntax) {
    const { prefix, suffix } = getCustomSyntaxParts(syntax);
    return `${prefix}text${suffix}`;
}

function buildCustomSyntaxStyle(syntax) {
    let style = `background: ${syntax.bgColor}; color: ${syntax.fgColor}; padding: 1px 4px; border-radius: 3px; display: inline; vertical-align: baseline; line-height: 1.3; box-decoration-break: clone; -webkit-box-decoration-break: clone;`;
    style += getCustomSyntaxCodeStyle(syntax);
    if (syntax.isBold) style += ' font-weight: bold;';
    if (syntax.isItalic) style += ' font-style: italic;';
    if (syntax.isUnderline) style += ' text-decoration: underline;';
    if (syntax.fontSize) style += ` font-size: ${syntax.fontSize}em;`;
    return style;
}

function applyCustomColorSyntaxes(text) {
    let formatted = text;
    getCustomSyntaxList().forEach(syntax => {
        const regex = getCustomSyntaxRegex(syntax, '(.+?)', true);
        if (!regex) return;
        const style = buildCustomSyntaxStyle(syntax);
        formatted = formatted.replace(regex, (match, content) => `<span style="${style}">${content}</span>`);
    });
    return formatted;
}

// Filtered version for Standard Markdown cells — only applies syntaxes with allowInStandardMarkdown: true
function applyCustomColorSyntaxesForStandardMarkdown(text) {
    let formatted = text;
    getCustomSyntaxList().forEach(syntax => {
        if (!syntax.allowInStandardMarkdown) return;
        const regex = getCustomSyntaxRegex(syntax, '(.+?)', true);
        if (!regex) return;
        const style = buildCustomSyntaxStyle(syntax);
        formatted = formatted.replace(regex, (match, content) => `<span style="${style}">${content}</span>`);
    });
    return formatted;
}

// Similar to applyCustomColorSyntaxes but preserves the markers in the output
function applyCustomColorSyntaxesRaw(text) {
    let formatted = text;
    getCustomSyntaxList().forEach(syntax => {
        const regex = getCustomSyntaxRegex(syntax, '(.+?)', true);
        if (!regex) return;
        const style = buildCustomSyntaxStyle(syntax);
        formatted = formatted.replace(regex, (match) => `<span style="${style}">${match}</span>`);
    });
    return formatted;
}

function expandHexColor(hex) {
    if (!hex || !hex.startsWith('#')) return hex;
    const color = hex.substring(1);
    if (color.length === 3) {
        return '#' + color[0] + color[0] + color[1] + color[1] + color[2] + color[2];
    }
    return hex;
}

function checkHasMarkdown(value) {
    if (!value && value !== 0) return false;
    const str = String(value);
    return (
        str.includes('||') ||
        str.includes('[[') ||
        str.includes('**') ||
        str.includes('__') ||
        str.includes('@@') ||
        str.includes('##') ||
        str.includes('```') ||
        str.includes('`') ||
        str.includes('~~') ||
        str.includes('==') ||
        str.includes('!!') ||
        str.includes('??') ||
        str.includes('^') ||
        str.includes('~') ||
        str.includes('ŝŝ') ||
        str.includes('<svg') ||
        str.includes('{fg:') ||
        str.includes('{bg:') ||
        str.includes('{link:') ||
        str.includes('![') ||
        str.includes('[[S:') ||
        str.includes('[[I:') ||
        str.includes('[[C:') ||
        str.includes('[[TOC]]') ||
        (str.includes('http') && str.includes('[')) ||
        str.includes('{{') ||
        str.includes('$') ||
        str.includes('\n- ') ||
        str.includes('\n-- ') ||
        str.includes('\n--- ') ||
        str.includes('\n---- ') ||
        str.includes('\n----- ') ||
        str.trim().startsWith('- ') ||
        str.trim().startsWith('-- ') ||
        str.trim().startsWith('--- ') ||
        str.trim().startsWith('---- ') ||
        str.trim().startsWith('----- ') ||
        /^\d+\.\s/m.test(str) ||
        /(?:^|\n)Table\*\d+/i.test(str) ||
        str.trim().startsWith('|') ||
        str.includes('\\(') ||
        /^-{5,}$/m.test(str) ||
        /^[A-Z]+-{5,}$/m.test(str) ||
        /^-{5,}[A-Z]+$/m.test(str) ||
        /^[A-Z]+-{5,}[A-Z]+$/m.test(str) ||
        /^-{5,}#[0-9a-fA-F]{3,6}/m.test(str) ||
        /^[A-Z]+-{5,}#[0-9a-fA-F]{3,6}/m.test(str) ||
        (str.includes('|') && str.split('|').length >= 2) ||
        str.includes('\n') ||
        /#[\d.]+#.+?#\/#/.test(str) ||
        /#[A-Z]+#.+?#\/#/.test(str) ||
        /:::(?:[A-Za-z0-9_#.-]+:::)?.*?:::/.test(str) ||
        str.includes('_.') ||
        /^Timeline(?:C)?(?:-[A-Z]+)?\*/m.test(str) ||
        /\[\d+(?:-[A-Z]+)?\]\S+/.test(str) ||
        getCustomSyntaxList().some(syntax => {
            const { prefix, suffix } = getCustomSyntaxParts(syntax);
            return prefix && suffix && str.includes(prefix) && str.includes(suffix);
        })
    );
}

function stripMarkdown(text, preserveLinks = false) {
    if (!text) return '';
    let stripped = String(text);
    stripped = stripped.replace(/<svg\b[\s\S]*?<\/svg\s*>/gi, ' [SVG] ');

    if (!preserveLinks) {
        stripped = stripped.replace(/\{link:([^}]*)\}(.+?)\{\/\}/g, '$1 $2');
        stripped = stripped.replace(/((?:https?|file):\/\/[^\s\[]+)\[(.+?)\]/g, '$1 $2');
    }

    stripped = stripped.replace(/!\[([^\]]*)\]\(([^)]*)\)/g, '$1');
    stripped = stripped.replace(/\$\$(.*?)\$\$/g, '$1');
    stripped = stripped.replace(/\$([^$]+)\$/g, '$1');
    stripped = stripped.replace(/\[\[(.+?)\]\]/g, '$1');
    stripped = stripped.replace(/\{(?:fg:[^}]*|bg:[^}]*)\}(.+?)\{\/\}/g, '$1');
    stripped = stripped.replace(/\*\*(.+?)\*\*/g, '$1');
    stripped = stripped.replace(/ŝŝ[\d.]+:(.+?)ŝŝ/g, '$1');
    stripped = stripped.replace(/ŝŝ(.+?)ŝŝ/g, '$1');
    stripped = stripped.replace(/_[A-Z]+_(.+?)__/g, '$1');
    stripped = stripped.replace(/__(.+?)__/g, '$1');
    stripped = stripped.replace(/@@(.+?)@@/g, '$1');
    stripped = stripped.replace(/#[\d.]+#(.+?)#\/#/g, '$1');
    stripped = stripped.replace(/#[A-Z]+#(.+?)#\/#/g, '$1');
    stripped = stripped.replace(/##(.+?)##/g, '$1');
    stripped = stripped.replace(/_\.(.+?)\._/g, '$1');
    stripped = stripped.replace(/:::(?:[A-Za-z0-9_#.-]+:::)?(.+?):::/g, '$1');
    stripped = stripped.replace(/^[A-Z]*-{5,}(?:[A-Z]+(?:-[A-Z]+)?|#[0-9a-fA-F]{3,6}(?:-#[0-9a-fA-F]{3,6})?)?$/gm, '');
    stripped = stripped.replace(/```(.+?)```/gs, '$1');
    stripped = stripped.replace(/`(.+?)`/g, '$1');
    stripped = stripped.replace(/~~(.+?)~~/g, '$1');
    stripped = stripped.replace(/==(.+?)==/g, '$1');
    stripped = stripped.replace(/!!(.+?)!!/g, '$1');
    stripped = stripped.replace(/\?\?(.+?)\?\?/g, '$1');
    stripped = stripped.replace(/\\\((.*?)\\\)/g, '$1');
    stripped = stripped.replace(/\[\[S:(.+?)\]\]/g, '$1');
    stripped = stripped.replace(/\[\[I:(\w+)(?::([^\]]+))?\]\]/g, (match, index, display) => display ? display.trim() : index);
    stripped = stripped.replace(/\[\[TOC\]\]/g, '');
    stripped = stripped.replace(/\^(.+?)\^/g, '$1');
    stripped = stripped.replace(/~(.+?)~/g, '$1');
    stripped = stripped.replace(/\{\{(.+?)\}\}/g, '$1');
    stripped = stripped.replace(/^\s*-\s+/gm, '');
    stripped = stripped.replace(/^\s*--\s+/gm, '');
    stripped = stripped.replace(/^\s*---\s+/gm, '');
    stripped = stripped.replace(/^Table\*\d+(?:_[^\s\n,]+)?(?:_[^\s\n,]+)?(?:[\n\s,]+)/i, '');
    stripped = stripped.replace(/^Timeline(?:C)?(?:-[A-Z]+)?\*(.+?)$/gm, '$1');
    stripped = stripped.replace(/\u200B/g, '');
    stripped = stripped.replace(/\[(\d+)(?:-[A-Z]+)?\](\S+)/g, '$2');

    getCustomSyntaxList().forEach(syntax => {
        const regex = getCustomSyntaxRegex(syntax);
        if (regex) stripped = stripped.replace(regex, '$1');
    });

    return stripped;
}

function renderInternalLinksAndToc(formatted) {
    const sheets = (typeof tableData !== 'undefined' && tableData && Array.isArray(tableData.sheets))
        ? tableData.sheets
        : [];

    formatted = formatted.replace(/\[\[S:([^\]:]+)(?::([^\]]+))?\]\]/g, (match, name, display) => {
        const displayName = display ? display.trim() : name.trim();
        return `<a href="#" class="sheet-link" data-sheet-name="${name.trim()}">${displayName}</a>`;
    });

    formatted = formatted.replace(/\[\[I:(\w+)(?::([^\]]+))?\]\]/g, (match, index, display) => {
        let idx = sheets.findIndex(s => s.customIndex === index);
        if (idx === -1) idx = parseInt(index, 10);
        const name = sheets[idx] ? sheets[idx].name : `Sheet ${idx}`;
        const displayName = display ? display.trim() : name;
        return `<a href="#" class="sheet-link" data-sheet-index="${idx}">${displayName}</a>`;
    });

    formatted = formatted.replace(/\[\[C:([^:\]]+):(\d+):(\d+)(?::([^\]]+))?\]\]/g, (match, sheetKey, row, col, display) => {
        let idx = sheets.findIndex(s => s.customIndex === sheetKey);
        if (idx === -1 && /^\d+$/.test(sheetKey)) idx = parseInt(sheetKey, 10);
        const sheet = sheets[idx];
        const label = display?.trim() || (sheet ? `${sheet.name} · R${+row + 1}C${+col + 1}` : `Cell ${row},${col}`);
        return `<a href="#" class="cell-link" data-sheet-index="${idx}" data-row="${row}" data-col="${col}">${label}</a>`;
    });

    formatted = formatted.replace(/\[\[TOC\]\]/g, () => {
        if (!sheets.length) return '';
        let tocHtml = '<div class="md-toc" style="background: rgba(0,0,0,0.05); padding: 15px; border-left: 4px solid #007bff; margin: 10px 0;">';
        tocHtml += '<div style="font-weight: bold; margin-bottom: 10px; font-size: 1.1em; color: #007bff;">Table of Contents</div>';
        tocHtml += '<ul style="list-style: none; padding: 0; margin: 0;">';
        sheets.forEach((sheet, idx) => {
            const isSubSheet = sheet.parentSheet !== undefined && sheet.parentSheet !== null;
            const style = isSubSheet ? 'margin-left: 20px; opacity: 0.8;' : 'font-weight: 500; margin-top: 5px;';
            const icon = isSubSheet ? '↳ ' : '📄 ';
            tocHtml += `<li style="${style}"><a href="#" class="sheet-link" data-sheet-index="${idx}" style="text-decoration: none; color: inherit; display: block; padding: 3px 0;">${icon}${sheet.name}</a></li>`;
        });
        tocHtml += '</ul></div>';
        return tocHtml;
    });

    return formatted;
}

function renderMdListItem(markerLength, content) {
    const icons = ['•', '◦', '▪', '▸', '−'];
    const icon = icons[markerLength - 1] || '•';
    return `<span style="display: inline-block; width: 100%; box-sizing: border-box; padding-left: ${markerLength}em; text-indent: -1em; white-space: pre-wrap;"><span style="display: inline-block; width: 1em; text-indent: 0;">${icon}</span>${content}</span>`;
}

function renderMdNumberedItem(number, content) {
    return `<span style="display: inline-block; width: 100%; box-sizing: border-box; padding-left: 2em; text-indent: -2em; white-space: pre-wrap;"><span style="display: inline-block; width: 2em; text-indent: 0;">${number}</span>${content}</span>`;
}

function applyInlineMarkdownFormatting(text, cellStyle = {}, options = {}) {
    let formatted = text;

    // Process simple inline formatting BEFORE KaTeX so KaTeX HTML cannot break ** / @@ regexes.
    formatted = formatted.replace(/ŝŝ([\d.]+):(.+?)ŝŝ/g, (match, thickness, content) =>
        `<span style="font-weight: bold; -webkit-text-stroke: ${thickness}px currentColor; text-stroke: ${thickness}px currentColor; paint-order: stroke fill;">${content}</span>`);
    formatted = formatted.replace(/ŝŝ(.+?)ŝŝ/g, (match, content) =>
        `<span style="font-weight: bold; -webkit-text-stroke: 2px currentColor; text-stroke: 2px currentColor; paint-order: stroke fill;">${content}</span>`);

    formatted = formatted.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    formatted = formatted.replace(/@@(.+?)@@/g, '<em>$1</em>');

    // KaTeX math rendering
    if (window.katex) {
        const renderMath = (math, displayMode, fallback) => {
            try {
                return window.katex.renderToString(math, { throwOnError: false, displayMode }).replace(/\n/g, '');
            } catch (e) {
                return fallback;
            }
        };
        formatted = formatted.replace(/\$\$(.*?)\$\$/g, (match, math) => renderMath(math, true, match));
        formatted = formatted.replace(/\$([^$]+)\$/g, (match, math) => renderMath(math, false, match));
        formatted = formatted.replace(/\\\((.*?)\\\)/g, (match, math) => renderMath(math, false, match));
    }

    // Links & Images
    formatted = formatted.replace(/\{link:([^}]+)\}(.+?)\{\/\}/g, (match, url, label) =>
        `<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`);

    formatted = formatted.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (match, alt, url) => {
        const parts = alt.split(';');
        const altText = parts[0];
        const widthStyle = parts[1] ? `width:${parts[1]}; ` : '';
        const heightStyle = parts[2] ? `height:${parts[2]}; ` : '';
        return `<img src="${url}" alt="${altText}" style="${widthStyle}${heightStyle}max-width:100%; object-fit:contain;">`;
    });

    formatted = formatted.replace(/((?:https?|file):\/\/[^\s\[]+)\[(.+?)\]/g, (match, url, label) =>
        `<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`);

    // Custom inline colors: {fg:color;bg:color}text{/}
    formatted = formatted.replace(/\{((?:fg:[^;}\s]+)?(?:;)?(?:bg:[^;}\s]+)?)\}(.+?)\{\/\}/g, (match, styles, content) => {
        const styleObj = {};
        const parts = styles.split(';').filter(p => p.trim());
        let hasBg = false;
        parts.forEach(part => {
            const [key, value] = part.split(':').map(s => s.trim());
            if (key === 'fg') styleObj.color = value;
            if (key === 'bg') {
                styleObj.backgroundColor = value;
                hasBg = true;
            }
        });
        if (hasBg) {
            styleObj.padding = '2px 8px';
            styleObj.borderRadius = '4px';
        }
        styleObj.display = 'inline';
        styleObj.verticalAlign = 'baseline';
        styleObj.lineHeight = '1.3';
        styleObj.wordBreak = 'normal';
        styleObj.overflowWrap = 'break-word';
        styleObj.boxDecorationBreak = 'clone';
        styleObj.WebkitBoxDecorationBreak = 'clone';
        const styleStr = Object.entries(styleObj).map(([k, v]) =>
            `${k.replace(/([A-Z])/g, '-$1').toLowerCase()}: ${v}`).join('; ');
        return `<span style="${styleStr}">${content}</span>`;
    });

    // Border box: #R#text#/#
    formatted = formatted.replace(/#([A-Z]+)#(.+?)#\/#/g, (match, colorCode, content) => {
        if (MD_COLOR_MAP[colorCode]) {
            return `<span style="outline: 2px solid ${MD_COLOR_MAP[colorCode]}; outline-offset: 4px; padding: 0; display: inline; box-decoration-break: slice; -webkit-box-decoration-break: slice; word-break: break-word; overflow-wrap: break-word; white-space: pre-wrap; line-height: 1.5;">${content}</span>`;
        }
        return match;
    });

    // Variable font size heading: #2#text#/#
    formatted = formatted.replace(/#([\d.]+)#(.+?)#\/#/g, (match, size, content) =>
        `<span style="font-size: ${size}em; font-weight: 600;">${content}</span>`);

    // Heading: ##text##
    formatted = formatted.replace(/##(.+?)##/g, '<span style="font-size: 1.3em; font-weight: 600;">$1</span>');

    // Wavy underline: _.text._
    formatted = formatted.replace(/_\.(.+?)\._/g, '<span style="text-decoration: underline wavy;">$1</span>');

    // Colored horizontal separator with optional background/text color for content below
    formatted = formatted.replace(/^([A-Z]+)?-{5,}((?:[A-Z]+(?:-[A-Z]+)?)|(?:#[0-9a-fA-F]{3,6}(?:-#[0-9a-fA-F]{3,6})?))?$/gm, (match, prefixColor, suffixColor) => {
        let separatorStyle = 'width: 100%; height: 4px; background: #000; margin: 6px 0; padding: 0; display: block; border: none; line-height: 0; font-size: 0;';
        if (prefixColor && MD_COLOR_MAP[prefixColor]) {
            separatorStyle = `width: 100%; height: 4px; background: ${MD_COLOR_MAP[prefixColor]}; margin: 6px 0; padding: 0; display: block; border: none; line-height: 0; font-size: 0;`;
        }
        let result = `<div class="md-separator" style="${separatorStyle}"></div>`;

        if (suffixColor) {
            let bgColor = '';
            let textColor = '';
            if (suffixColor.startsWith('#')) {
                const hexParts = suffixColor.split('-');
                bgColor = expandHexColor(hexParts[0]);
                textColor = hexParts[1] ? expandHexColor(hexParts[1]) : '';
            } else if (suffixColor.includes('-')) {
                const [bgCode, textCode] = suffixColor.split('-');
                bgColor = MD_COLOR_MAP[bgCode] || '';
                textColor = MD_COLOR_MAP[textCode] || '';
            } else if (MD_COLOR_MAP[suffixColor]) {
                bgColor = MD_COLOR_MAP[suffixColor];
            }
            if (bgColor) {
                result += `<div class="md-bg-section" data-bg-color="${bgColor}" data-text-color="${textColor}">`;
            }
        }
        return result;
    });

    // Colored underline: _R_text__ (must come before regular underline)
    formatted = formatted.replace(/_([A-Z]+)_(.+?)__/g, (match, colorCode, content) => {
        if (MD_COLOR_MAP[colorCode]) {
            return `<u style="text-decoration-color: ${MD_COLOR_MAP[colorCode]}; text-decoration-thickness: 2px;">${content}</u>`;
        }
        return match;
    });

    formatted = formatted.replace(/__(.+?)__/g, '<u>$1</u>');
    formatted = formatted.replace(/~~(.+?)~~/g, '<del>$1</del>');

    if (cellStyle.superscriptMode !== false) {
        formatted = formatted.replace(/\^(.+?)\^/g, '<sup>$1</sup>');
    }
    formatted = formatted.replace(/~(.+?)~/g, '<sub>$1</sub>');

    // Line-based list items (used by oldParseMarkdownBody with originalLine before KaTeX runs)
    if (options.originalLine !== undefined) {
        const trimmedOrig = options.originalLine.trim();
        const bulletMatch = trimmedOrig.match(/^(-{1,5})\s/);
        if (bulletMatch) {
            const content = formatted.replace(/^\s*-{1,5}\s/, '');
            formatted = renderMdListItem(bulletMatch[1].length, content);
        }
        if (/^\d+\.\s/.test(trimmedOrig)) {
            const numMatch = options.originalLine.match(/^(\s*)(\d+\.\s)(.+)$/);
            if (numMatch) {
                const content = formatted.replace(/^\s*\d+\.\s/, '');
                formatted = renderMdNumberedItem(numMatch[2], content);
            }
        }
    }

    formatted = formatted.replace(/`(.+?)`/g, '<code>$1</code>');
    formatted = formatted.replace(/==(.+?)==/g, '<mark>$1</mark>');
    formatted = formatted.replace(/!!(.+?)!!/g, '<span style="background: #ff0000; color: #ffffff; padding: 2px 6px; border-radius: 3px; display: inline; vertical-align: baseline; line-height: 1.3; box-decoration-break: clone; -webkit-box-decoration-break: clone; word-break: normal; overflow-wrap: break-word;">$1</span>');
    formatted = formatted.replace(/\?\?(.+?)\?\?/g, '<span style="background: #0000ff; color: #ffffff; padding: 2px 6px; border-radius: 3px; display: inline; vertical-align: baseline; line-height: 1.3; box-decoration-break: clone; -webkit-box-decoration-break: clone; word-break: normal; overflow-wrap: break-word;">$1</span>');

    formatted = renderInternalLinksAndToc(formatted);

    // Collapsible text: {{text}}
    formatted = formatted.replace(/\{\{(.+?)\}\}/g, (match, content) => {
        const id = 'collapse-' + Math.random().toString(36).substr(2, 9);
        return `<span class="collapsible-wrapper"><button class="collapsible-toggle" onclick="toggleCollapsible('${id}')" title="Click to show/hide">👁️</button><span id="${id}" class="collapsible-content" style="display: none;">${content}</span></span>`;
    });

    // Correct Answer: [[text]]
    formatted = formatted.replace(/\[\[(.+?)\]\]/g, '<span class="correct-answer">$1</span>');

    // Word Connectors: [1]Word or [1-R]Word
    formatted = formatted.replace(/\[(\d+)(?:-([A-Z]+))?\](\S+)/g, (match, connId, colorCode, word) => {
        const color = (colorCode && MD_COLOR_MAP[colorCode])
            ? MD_COLOR_MAP[colorCode]
            : MD_CONNECTOR_COLORS[(parseInt(connId, 10) - 1) % MD_CONNECTOR_COLORS.length];
        return `<span class="word-connector" data-conn-id="${connId}" data-conn-color="${color}">${word}</span>`;
    });

    // Timeline: Timeline*Name / Timeline-R*Name / TimelineC-B*Name
    formatted = formatted.replace(/^(Timeline(?:C)?)(?:-([A-Z]+))?\*(.+?)$/gm, (match, type, colorCode, name) => {
        const alignStyle = type === 'TimelineC' ? 'align-items: center;' : 'align-items: flex-start;';
        const separatorColor = (colorCode && MD_COLOR_MAP[colorCode]) ? MD_COLOR_MAP[colorCode] : '#ffffff';
        return `<div class="md-timeline" style="display: flex; gap: 12px; margin: 8px 0; ${alignStyle}">` +
            `<div class="md-timeline-left" style="flex: 0 0 150px; text-align: left; font-weight: 600; line-height: 1.4;">${name}</div>` +
            `<div class="md-timeline-separator" style="width: 3px; background: ${separatorColor}; align-self: stretch; margin-top: 2px;"></div>` +
            `<div class="md-timeline-right" style="flex: 1; line-height: 1.4;">`;
    });

    // Inline list support for table cells (split by <br> or \n)
    if (options.includeInlineLists && (formatted.includes('- ') || formatted.includes('. '))) {
        const lines = formatted.split(/<br>|\n/g);
        formatted = lines.map(line => {
            const trimmed = line.trim();
            const listMatch = trimmed.match(/^(-{1,5})\s/);
            if (listMatch) {
                return renderMdListItem(listMatch[1].length, line.replace(/^\s*-{1,5}\s/, ''));
            }
            const numMatch = trimmed.match(/^(\d+\.\s)(.+)$/);
            if (numMatch) {
                return renderMdNumberedItem(numMatch[1], numMatch[2]);
            }
            return line;
        }).join('<br>');
    }

    formatted = applyCustomColorSyntaxes(formatted);

    // Title text: :::Params:::Text::: or :::Text:::
    formatted = formatted.replace(/:::(?:([A-Za-z0-9_#.-]+):::)?(.*?):::/g, (match, params, content) => {
        let borderColor = '#000';
        let borderWidth = '1px';
        let fontSize = 'inherit';
        let textColor = 'inherit';

        if (params) {
            params.split('_').forEach(part => {
                const upperPart = part.toUpperCase();
                if (/^\d+px$/.test(part)) {
                    borderWidth = part;
                } else if (/^[\d.]+(em|rem|px)$/.test(part)) {
                    fontSize = part;
                } else if (part.startsWith('f-')) {
                    const fColor = part.substring(2).toUpperCase();
                    if (MD_COLOR_MAP[fColor]) textColor = MD_COLOR_MAP[fColor];
                    else if (/^#[0-9a-fA-F]{3,6}$/.test(part.substring(2))) textColor = part.substring(2);
                } else if (MD_COLOR_MAP[upperPart]) {
                    borderColor = MD_COLOR_MAP[upperPart];
                } else if (/^#[0-9a-fA-F]{3,6}$/.test(part)) {
                    borderColor = part;
                }
            });
        }

        return `<div class="md-title" style="border-top: ${borderWidth} solid ${borderColor}; border-bottom: ${borderWidth} solid ${borderColor}; padding: 10px 0; margin: 0; text-align: center; font-weight: bold; width: 100%; font-size: ${fontSize}; color: ${textColor};">${content}</div>`;
    });

    return formatted;
}

/* ----------  COMMA-TABLE → CSS-GRID  ---------- */
function parseCommaTable(cols, text, borderColor, borderWidth, cellStyle = {}) {
    const items = text.split(',').map(c => c.trim());
    const gridStyle = `--cols:${cols};`;
    const bColor = borderColor || '#000000';
    const bWidth = borderWidth || '1px';
    const cellCss = `border: ${bWidth} solid ${bColor} !important;`;

    const rowspans = {};
    items.forEach((item, i) => {
        if (item.trim() === '^^') {
            const col = i % cols;
            const row = Math.floor(i / cols);
            let targetRow = row - 1;
            while (targetRow >= 0) {
                const targetIndex = targetRow * cols + col;
                if (targetIndex < items.length && items[targetIndex].trim() !== '^^') break;
                targetRow--;
            }
            if (targetRow >= 0) {
                const targetKey = `${targetRow}-${col}`;
                rowspans[targetKey] = (rowspans[targetKey] || 1) + 1;
            }
        }
    });

    const rowsWithRowspan = new Set();
    Object.entries(rowspans).forEach(([key, span]) => {
        if (span > 1) {
            const [row] = key.split('-').map(Number);
            for (let r = row; r < row + span; r++) rowsWithRowspan.add(r);
        }
    });

    let html = `<div class="md-grid" style="${gridStyle}">`;
    items.forEach((item, i) => {
        if (i === items.length - 1 && item === '') return;
        const col = i % cols;
        const row = Math.floor(i / cols);
        if (item.trim() === '^^') return;

        const key = `${row}-${col}`;
        const rowspan = rowspans[key] || 1;
        const rowspanRowClass = rowsWithRowspan.has(row) ? ' md-rowspan-row' : '';
        const rowspanAttr = rowspan > 1 ? ` rowspan="${rowspan}" style="grid-row: span ${rowspan}; ${cellCss}"` : ` style="${cellCss}"`;
        html += `<div class="md-cell${rowspanRowClass}"${rowspanAttr}>${parseMarkdownInline(item, cellStyle)}</div>`;
    });
    html += '</div>';
    return html;
}

/* ----------  PIPE-TABLE → CSS-GRID  ---------- */
function parseGridTable(lines, cellStyle = {}) {
    const rows = lines.map(l => {
        const trimmed = l.trim().replace(/^\||\|$/g, '').trim();
        const cells = trimmed.split('|').map(c => c.trim());

        const delimiters = ['**', '==', '!!', '??', '@@', '##', '~~', '<<', '>>'];
        getCustomSyntaxList().forEach(syntax => {
            const { prefix, suffix } = getCustomSyntaxParts(syntax);
            [prefix, suffix].filter(Boolean).forEach(delimiter => {
                if (!delimiters.includes(delimiter)) delimiters.push(delimiter);
            });
        });

        let openDelims = [];
        for (let i = 0; i < cells.length; i++) {
            let cell = cells[i];
            const newOpenDelims = [];

            for (const delim of delimiters) {
                const wasOpen = openDelims.includes(delim);
                const regex = new RegExp(delim.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'g');
                const countInCell = (cell.match(regex) || []).length;
                if (wasOpen) cell = delim + cell;
                const totalCount = wasOpen ? countInCell + 1 : countInCell;
                if (totalCount % 2 === 1) {
                    cell = cell + delim;
                    newOpenDelims.push(delim);
                }
            }

            cells[i] = cell;
            openDelims = newOpenDelims;
        }
        return cells;
    });

    const cols = rows[0].length;
    const hasHeaderSeparator = rows.length > 1 && rows[1].every(cell => /^-+$/.test(cell.trim()));
    const isRuled = rows.length > 1 && rows[1].every(cell => /^━+$/.test(cell.trim()));
    const dataRows = (hasHeaderSeparator || isRuled) ? [rows[0], ...rows.slice(2)] : rows;
    const hasHeader = hasHeaderSeparator || isRuled;

    const columnColors = [];
    const grid = dataRows.map((r, rowIndex) =>
        r.map((c, colIndex) => {
            let align = 'left';
            let content = c;
            let borderColor = null;

            const extractAlign = () => {
                if (content.startsWith(':') && content.endsWith(':') && content.length > 2) {
                    align = 'center';
                    content = content.slice(1, -1).trim();
                } else if (content.endsWith(':') && !content.startsWith(':')) {
                    align = 'right';
                    content = content.slice(0, -1).trim();
                }
            };

            if (rowIndex === 0) {
                const columnColorMatch = content.match(/^:([A-Z]+)-A:(.+)$/);
                if (columnColorMatch && MD_COLOR_MAP[columnColorMatch[1]]) {
                    columnColors[colIndex] = MD_COLOR_MAP[columnColorMatch[1]];
                    borderColor = columnColors[colIndex];
                    content = columnColorMatch[2];
                    extractAlign();
                }
            }

            if (!borderColor) {
                const colorAlignMatch = content.match(/^:([A-Z]+):(.+)$/);
                if (colorAlignMatch && MD_COLOR_MAP[colorAlignMatch[1]]) {
                    borderColor = MD_COLOR_MAP[colorAlignMatch[1]];
                    content = colorAlignMatch[2];
                    extractAlign();
                }
            }

            if (!borderColor && columnColors[colIndex]) {
                borderColor = columnColors[colIndex];
            }

            if (!borderColor && !content.match(/^:[A-Z]+:/)) {
                extractAlign();
            }

            return {
                content: parseMarkdownInline(content, cellStyle),
                align,
                borderColor
            };
        })
    );

    const rowspans = {};
    grid.forEach((row, rowIndex) => {
        row.forEach((cell, colIndex) => {
            if (cell.content.trim() === '^^') {
                let targetRow = rowIndex - 1;
                while (targetRow >= 0 && grid[targetRow][colIndex].content.trim() === '^^') targetRow--;
                if (targetRow >= 0) {
                    const targetKey = `${targetRow}-${colIndex}`;
                    rowspans[targetKey] = (rowspans[targetKey] || 1) + 1;
                }
            }
        });
    });

    const rowsWithRowspan = new Set();
    Object.entries(rowspans).forEach(([key, span]) => {
        if (span > 1) {
            const [row] = key.split('-').map(Number);
            for (let r = row; r < row + span; r++) rowsWithRowspan.add(r);
        }
    });

    let html = `<div class="md-grid${isRuled ? ' md-ruled' : ''}" style="--cols:${cols}">`;
    grid.forEach((row, i) => {
        row.forEach((cell, colIndex) => {
            if (cell.content.trim() === '^^') return;
            const key = `${i}-${colIndex}`;
            const rowspan = rowspans[key] || 1;
            const isInRowspanRow = rowsWithRowspan.has(i);

            const styles = [];
            if (cell.align !== 'left') styles.push(`text-align: ${cell.align}`);
            if (cell.borderColor) styles.push(`border-right-color: ${cell.borderColor} !important`);
            if (rowspan > 1) styles.push(`grid-row: span ${rowspan}`);
            const styleAttr = styles.length > 0 ? ` style="${styles.join('; ')}"` : '';

            const emptyClass = cell.content.trim() === '-' ? ' md-empty' : '';
            const isHeader = hasHeader && i === 0;
            const rowspanAttr = rowspan > 1 ? ` rowspan="${rowspan}"` : '';
            const rowspanRowClass = isInRowspanRow ? ' md-rowspan-row' : '';
            const rowspanTopClass = (isInRowspanRow && !rowsWithRowspan.has(i - 1)) ? ' md-rowspan-top' : '';
            const firstRowClass = (isRuled && i === 0) ? ' md-first-row' : '';
            const firstColClass = colIndex === 0 ? ' md-first-col' : '';
            html += `<div class="md-cell ${isHeader ? 'md-header' : ''}${emptyClass}${rowspanRowClass}${rowspanTopClass}${firstRowClass}${firstColClass}"${rowspanAttr}${styleAttr}>${cell.content}</div>`;
        });
    });
    html += '</div>';
    return html;
}

function parseMarkdownInline(text, cellStyle = {}) {
    return applyInlineMarkdownFormatting(text, cellStyle, { includeInlineLists: true });
}

function distributeTableFormatting(text) {
    if (!text || !text.includes('|')) return text;

    return text.split('\n').map(line => {
        if (!line.includes('|')) return line;

        const trimmedLine = line.trim();
        const hasLeadingPipe = trimmedLine.startsWith('|');
        const hasTrailingPipe = trimmedLine.endsWith('|') && trimmedLine.length > 1;

        let current = trimmedLine;
        if (hasLeadingPipe) current = current.substring(1);
        if (hasTrailingPipe) current = current.substring(0, current.length - 1);

        const prefixes = [];
        const suffixes = [];
        const simpleTags = ['**', '==', '__', '~~', '!!', '??', '^', '~', '`', '@@'];

        let changed = true;
        while (changed) {
            changed = false;
            const checkStr = current.trim();
            const firstPipeIdx = current.indexOf('|');
            if (firstPipeIdx === -1) break;

            for (const tag of simpleTags) {
                if (checkStr.startsWith(tag)) {
                    const firstTagIdx = current.indexOf(tag);
                    const lastPipeIdx = current.lastIndexOf('|');
                    const lastTagIdx = current.lastIndexOf(tag);
                    if (lastTagIdx > lastPipeIdx) {
                        const localClosingIdx = current.indexOf(tag, firstTagIdx + tag.length);
                        if (localClosingIdx === -1 || localClosingIdx >= firstPipeIdx) {
                            prefixes.push(tag);
                            suffixes.unshift(tag);
                            current = current.substring(0, firstTagIdx) +
                                current.substring(firstTagIdx + tag.length, lastTagIdx) +
                                current.substring(lastTagIdx + tag.length);
                            changed = true;
                            break;
                        }
                    }
                }
            }
            if (changed) continue;

            const hashMatch = checkStr.match(/^#([A-Z]+|[\d.]+)#/);
            if (hashMatch) {
                const startTag = hashMatch[0];
                const firstStartIdx = current.indexOf(startTag);
                const lastPipeIdx = current.lastIndexOf('|');
                const lastEndIdx = current.lastIndexOf('#/#');
                if (lastEndIdx > lastPipeIdx) {
                    const localClosingIdx = current.indexOf('#/#', firstStartIdx + startTag.length);
                    if (localClosingIdx === -1 || localClosingIdx >= firstPipeIdx) {
                        prefixes.push(startTag);
                        suffixes.unshift('#/#');
                        current = current.substring(0, firstStartIdx) +
                            current.substring(firstStartIdx + startTag.length, lastEndIdx) +
                            current.substring(lastEndIdx + 3);
                        changed = true;
                        continue;
                    }
                }
            }

            const strokeStartMatch = checkStr.match(/^ŝŝ(?:[\d.]+:)?/);
            if (strokeStartMatch) {
                const startTag = strokeStartMatch[0];
                const firstStartIdx = current.indexOf(startTag);
                const lastPipeIdx = current.lastIndexOf('|');
                let lastEndIdx = current.lastIndexOf('ŝŝ');
                let endTagLen = 2;
                if (lastEndIdx > 0 && current[lastEndIdx - 1] === ' ') {
                    lastEndIdx--;
                    endTagLen = 3;
                }
                if (lastEndIdx > lastPipeIdx) {
                    const localClosingIdx = current.indexOf('ŝŝ', firstStartIdx + startTag.length);
                    if (localClosingIdx === -1 || localClosingIdx >= firstPipeIdx) {
                        prefixes.push(startTag);
                        suffixes.unshift(current.substring(lastEndIdx, lastEndIdx + endTagLen));
                        current = current.substring(0, firstStartIdx) +
                            current.substring(firstStartIdx + startTag.length, lastEndIdx) +
                            current.substring(lastEndIdx + endTagLen);
                        changed = true;
                        continue;
                    }
                }
            }
        }

        if (prefixes.length > 0) {
            const fullPrefix = prefixes.join('');
            const fullSuffix = suffixes.join('');
            const result = current.split('|').map(p => `${fullPrefix}${p}${fullSuffix}`).join('|');
            const leadingSpace = line.match(/^\s*/)[0];
            const trailingSpace = line.match(/\s*$/)[0];
            return leadingSpace + (hasLeadingPipe ? '|' : '') + result + (hasTrailingPipe ? '|' : '') + trailingSpace;
        }

        return line;
    }).join('\n');
}

function sanitizeCellSvg(svgText, scalePercent = null) {
    const parsed = new DOMParser().parseFromString(svgText, 'image/svg+xml');
    const root = parsed.documentElement;
    if (!root || root.localName.toLowerCase() !== 'svg' || parsed.querySelector('parsererror')) return '';
    const allowedTags = new Set(['svg','g','path','rect','circle','ellipse','line','polyline','polygon','text','tspan','defs','lineargradient','radialgradient','stop','clippath','mask','title','desc','filter','fedropshadow','fegaussianblur','feblend','fecomposite','feoffset','feflood','femerge','femergenode','fecolormatrix','fecomponenttransfer','fefuncr','fefuncg','fefuncb','fefunca','image','use','symbol','pattern']);
    const allowedAttrs = new Set(['viewBox','width','height','x','y','x1','x2','y1','y2','cx','cy','r','rx','ry','d','points','fill','fill-rule','fill-opacity','stroke','stroke-width','stroke-opacity','stroke-linecap','stroke-linejoin','stroke-dasharray','stroke-dashoffset','opacity','color','transform','font-size','font-family','font-weight','text-anchor','dominant-baseline','offset','stop-color','stop-opacity','id','xmlns','preserveAspectRatio','clip-path','mask','filter','dx','dy','stdDeviation','flood-color','flood-opacity','result','in','in2','mode','values','type','tableValues','slope','intercept','amplitude','exponent','k1','k2','k3','k4','operator','order','kernelMatrix','divisor','bias','edgeMode','kernelUnitLength','preserveAlpha','gradientUnits','gradientTransform','patternUnits','patternTransform','patternContentUnits','href','xlink:href','spacing','startOffset','method','side','lengthAdjust','textLength','rotate','visibility','display','overflow','color-interpolation-filters','color-rendering','image-rendering','shape-rendering','text-rendering','paint-order']);
    const allowedStyleProps = new Set(['fill','fill-opacity','fill-rule','stroke','stroke-width','stroke-opacity','stroke-linecap','stroke-linejoin','stroke-dasharray','stroke-dashoffset','opacity','color','font-size','font-family','font-weight','text-anchor','dominant-baseline','stop-color','stop-opacity','filter','overflow','visibility','display','color-interpolation-filters','paint-order']);
    const clean = (node) => {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.nodeValue);
        if (node.nodeType !== Node.ELEMENT_NODE || !allowedTags.has(node.localName.toLowerCase())) return document.createDocumentFragment();
        const out = document.createElementNS('http://www.w3.org/2000/svg', node.localName);
        for (const attr of Array.from(node.attributes)) {
            if (attr.name.toLowerCase() === 'style') {
                const safeStyles = attr.value.split(';').map(rule => {
                    const colon = rule.indexOf(':');
                    if (colon < 0) return '';
                    const name = rule.slice(0, colon).trim().toLowerCase();
                    const value = rule.slice(colon + 1).trim();
                    if (!allowedStyleProps.has(name) || /url\s*\(\s*(?!#)/i.test(value) || /expression\s*\(|javascript:/i.test(value)) return '';
                    return `${name}:${value}`;
                }).filter(Boolean).join(';');
                if (safeStyles) out.setAttribute('style', safeStyles);
                continue;
            }
            const attrName = attr.name.toLowerCase() === 'viewbox' ? 'viewBox' : attr.name;
            const hasExternalUrl = /url\s*\(\s*(?!#)/i.test(attr.value);
            if (!allowedAttrs.has(attrName) || hasExternalUrl) continue;
            if (['clip-path','mask'].includes(attrName) && !/^url\(#[\w-]+\)$/.test(attr.value)) continue;
            out.setAttribute(attrName, attr.value);
        }
        node.childNodes.forEach(child => out.appendChild(clean(child)));
        return out;
    };
    const wrapper = document.createElement('div');
    const cleanSvg = clean(root);
    const existingStyle = cleanSvg.getAttribute('style') || '';
    const sizingStyle = scalePercent !== null ? `width:${scalePercent}%;` : '';
    cleanSvg.setAttribute('style', `${existingStyle};${sizingStyle}height:auto;max-width:100%;display:block`);
    wrapper.appendChild(cleanSvg);
    return wrapper.innerHTML;
}

function parseMarkdown(text, cellStyle = {}) {
    if (!text) return '';
    const svgBlocks = [];
    const addSvgToken = (svg, scalePercent = null) => {
        const token = `CELL_SVG_BLOCK_${svgBlocks.length}_END`;
        const scale = scalePercent === null ? null : Math.max(1, Math.min(100, parseFloat(scalePercent)));
        svgBlocks.push(sanitizeCellSvg(svg, scale));
        return token;
    };
    let prepared = String(text).replace(/(?:^|\n)\s*(\d+(?:\.\d+)?)%\s*\n\s*(<svg\b[\s\S]*?<\/svg\s*>)/gi,
        (match, percent, svg) => `\n${addSvgToken(svg, percent)}`);
    prepared = prepared.replace(/<svg\b[\s\S]*?<\/svg\s*>/gi, svg => addSvgToken(svg));
    let html = parseMarkdownCore(prepared, cellStyle);
    svgBlocks.forEach((svg, index) => { html = html.replace(`CELL_SVG_BLOCK_${index}_END`, svg); });
    return html;
}

function parseMarkdownCore(text, cellStyle = {}) {
    if (!text) return '';

    text = distributeTableFormatting(text);

    // Table*N detection (allow text before table)
    const tableRegex = /(?:^|\n)Table\*(\d+)(?:\s*_\s*([^\s\n,]+))?(?:\s*_\s*([^\s\n,]+))?(?:[\n\s,]+)([\s\S]*)/i;
    const tableMatch = text.match(tableRegex);
    if (tableMatch) {
        let preText = '';
        if (tableMatch.index > 0) {
            const textBefore = text.substring(0, tableMatch.index);
            preText = oldParseMarkdownBody(textBefore.split('\n'), cellStyle);
        }
        if (tableMatch[0].startsWith('\n')) {
            const trimmedPre = preText.trim();
            if (!trimmedPre.endsWith('</div>') && !trimmedPre.endsWith('</span>')) {
                preText += '\n';
            }
        }

        const cols = parseInt(tableMatch[1], 10);
        const param1 = tableMatch[2];
        const param2 = tableMatch[3];
        const content = tableMatch[4];

        let borderColor = null;
        let borderWidth = null;
        const isSize = (s) => s && /^\d+(?:px|em|rem|%)$/i.test(s);

        if (param1) {
            if (isSize(param1)) borderWidth = param1;
            else borderColor = param1;
        }
        if (param2) {
            if (isSize(param2)) borderWidth = param2;
            else if (!borderColor) borderColor = param2;
        }

        const endRegex = /(?:^|\n)Table\*end[ \t]*(?:\n)?/i;
        const endMatch = content.match(endRegex);
        if (endMatch) {
            const splitIndex = endMatch.index;
            const currentTableContent = content.substring(0, splitIndex);
            const remainingContent = content.substring(splitIndex + endMatch[0].length);
            const currentTableHtml = parseCommaTable(cols, currentTableContent, borderColor, borderWidth, cellStyle);
            const separator = (remainingContent.startsWith('\n') || currentTableHtml.trim().endsWith('</div>')) ? '' : '\n';
            return preText + currentTableHtml + separator + parseMarkdown(remainingContent, cellStyle);
        }

        const nextTableMatch = content.match(tableRegex);
        if (nextTableMatch) {
            const splitIndex = nextTableMatch.index;
            const currentTableContent = content.substring(0, splitIndex);
            const remainingContent = content.substring(splitIndex);
            const currentTableHtml = parseCommaTable(cols, currentTableContent, borderColor, borderWidth, cellStyle);
            const separator = (remainingContent.startsWith('\n') || currentTableHtml.trim().endsWith('</div>')) ? '' : '\n';
            return preText + currentTableHtml + separator + parseMarkdown(remainingContent, cellStyle);
        }

        return preText + parseCommaTable(cols, content, borderColor, borderWidth, cellStyle);
    }

    /* -----  GRID-TABLE DETECTION  ----- */
    const lines = text.split('\n');
    const isTableLine = (line) => {
        const trimmed = line.trim();
        return trimmed.startsWith('|') || (trimmed.includes('|') && trimmed.split('|').length >= 2);
    };

    if (lines.some(l => isTableLine(l))) {
        const blocks = [];
        let cur = [];
        let inGrid = false;

        lines.forEach(l => {
            const isGrid = isTableLine(l);
            if (isGrid !== inGrid) {
                if (cur.length) blocks.push({ grid: inGrid, lines: cur });
                cur = [];
                inGrid = isGrid;
            }
            cur.push(l);
        });
        if (cur.length) blocks.push({ grid: inGrid, lines: cur });

        const processedBlocks = blocks.map(b => ({
            content: b.grid ? parseGridTable(b.lines, cellStyle) : oldParseMarkdownBody(b.lines, cellStyle),
            isGrid: b.grid
        }));

        return processedBlocks.reduce((acc, item, i) => {
            if (i === 0) return item.content;
            const prev = processedBlocks[i - 1];
            const isBlock = (c) => {
                const t = c.trim();
                return t.endsWith('</div>') || (t.endsWith('</span>') && t.includes('display: inline-block'));
            };
            if ((prev.isGrid || item.isGrid || isBlock(prev.content) || isBlock(item.content)) &&
                item.content.trim() !== '' && prev.content.trim() !== '') {
                const needsExtraGapBeforeGrid = item.isGrid && prev.content.endsWith('\n');
                return acc + (needsExtraGapBeforeGrid ? '\n' : '') + item.content;
            }
            return acc + '\n' + item.content;
        }, '');
    }

    return oldParseMarkdownBody(lines, cellStyle);
}

function oldParseMarkdownBody(lines, cellStyle = {}) {
    let inCodeBlock = false;
    const formattedLines = lines.map(line => {
        if (line.trim() === '```') {
            inCodeBlock = !inCodeBlock;
            return '';
        }
        if (inCodeBlock) {
            return `<code>${line}</code>`;
        }
        return applyInlineMarkdownFormatting(line, cellStyle, { originalLine: line });
    });

    // Post-process to close timeline divs and handle background sections
    const processedLines = [];
    let inTimeline = false;
    let inBgSection = false;
    let bgColor = '';
    let textColor = '';

    for (let i = 0; i < formattedLines.length; i++) {
        const line = formattedLines[i];
        const isTimelineStart = line.includes('class="md-timeline"');
        const isListItem = line.trim().startsWith('<span style="display: inline-block; width: 100%') &&
            (line.includes('•') || line.includes('◦') || line.includes('▪') || line.includes('▸') || line.includes('−'));
        const isEmpty = line.trim() === '';

        const bgSectionMatch = line.match(/<div class="md-bg-section" data-bg-color="([^"]+)" data-text-color="([^"]*)">/);
        const isSeparator = line.includes('class="md-separator"');

        if (isSeparator && bgSectionMatch) {
            if (inBgSection) processedLines.push('</div>');
            processedLines.push(line);
            bgColor = bgSectionMatch[1];
            textColor = bgSectionMatch[2];
            let styleStr = `background-color: ${bgColor}; padding: 2px 6px; margin: 0;`;
            if (textColor) styleStr += ` color: ${textColor};`;
            processedLines.push(`<div style="${styleStr}">`);
            inBgSection = true;
            continue;
        }

        if (isSeparator && inBgSection) {
            processedLines.push('</div>');
            inBgSection = false;
            bgColor = '';
            processedLines.push(line);
            continue;
        }

        if (isSeparator) {
            processedLines.push(line);
            continue;
        }

        if (isTimelineStart) {
            processedLines.push(line);
            inTimeline = true;
        } else if (inTimeline && isEmpty) {
            processedLines.push('</div></div>');
            processedLines.push(line);
            inTimeline = false;
        } else if (inTimeline && !isListItem && line.trim() !== '') {
            processedLines.push('</div></div>');
            processedLines.push(line);
            inTimeline = false;
        } else {
            processedLines.push(line);
        }
    }

    if (inTimeline) processedLines.push('</div></div>');
    if (inBgSection) processedLines.push('</div>');

    return processedLines.reduce((acc, line, i) => {
        if (i === 0) return line;
        const prev = processedLines[i - 1];
        const isBlock = (l) => {
            if (!l) return false;
            const t = l.trim();
            return t.includes('class="md-separator"') ||
                t.includes('class="md-title"') ||
                t.includes('class="md-grid"') ||
                t.includes('class="md-timeline"') ||
                t.includes('class="md-bg-section"') ||
                t.startsWith('<div style="background-color:') ||
                (t.startsWith('<span style="display: inline-block; width: 100%') &&
                    (t.includes('•') || t.includes('◦') || t.includes('▪') || t.includes('▸') || t.includes('−') || /\d+\.\s/.test(t)));
        };
        const isTimelineEnd = line === '</div></div>';
        if (isBlock(line) || isBlock(prev) || isTimelineEnd) {
            if (line.trim() !== '' && prev.trim() !== '') {
                return acc + line;
            }
        }
        return acc + '\n' + line;
    }, '');
}