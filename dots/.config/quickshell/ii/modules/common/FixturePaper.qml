pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell

// The fixture's documents as paper: each page's words, and those words drawn as a sheet of A4 with a letterhead,
// paragraphs and a table of amounts, in an SVG of its own (a data: URL), so no file is kept for any. All invented, from the
// document's title, company and page number: household paperwork in Spanish, as the demo's titles are.
Singleton {
    id: root
    readonly property int width: 595 // A4, in points
    readonly property int height: 842
    readonly property var sentences: [
        "Le informamos de que los datos de este documento se han revisado y son los que constan en su expediente a la fecha indicada arriba.",
        "El importe se cargará en la cuenta que nos facilitó, entre los días cinco y diez del mes siguiente, salvo que nos indique otra forma de pago.",
        "Conserve esta copia junto con el resto de la documentación del hogar. Puede pedir un duplicado sin coste durante los próximos cinco años.",
        "Si algún dato no es correcto, escríbanos en los treinta días siguientes a la recepción y lo corregiremos en el siguiente envío.",
        "Las condiciones de esta página sustituyen a las anteriores y se aplican desde el primer día del mes en curso, sin necesidad de aviso previo.",
        "Quedan incluidos los trabajos de mantenimiento, la atención telefónica y las visitas del servicio técnico en días laborables.",
        "Para cualquier consulta tenga a mano el número de referencia que figura al pie de cada página."]
    readonly property var concepts: ["Cuota mensual", "Servicio de atención", "Mantenimiento", "Ajuste del mes anterior", "Gastos de gestión", "Impuestos"]

    function amount(cents) {
        return `${Math.floor(cents / 100)},${String(cents % 100).padStart(2, "0")} €`;
    }
    function wrapped(text, most) { // Its lines, a word longer than one cut to fit
        return text.split(" ").reduce((lines, word) => {
            const last = lines[lines.length - 1];
            return `${last} ${word}`.trim().length <= most ? lines.slice(0, -1).concat([`${last} ${word}`.trim()]) : lines.concat([word.slice(0, most)]);
        }, [""]);
    }
    // A page's words: { company, title (its lines, on the first page), paragraphs (each its lines), rows ([concept, amount]), foot }
    function sheet(paper, page) {
        const rows = page % 3 === 0 ? root.concepts.map((concept, i) => [concept, 1240 + (page * 37 + i * 613) % 5200]) : [];
        return {company: paper.correspondent || "Sin remitente", title: page === 0 ? root.wrapped(paper.title ?? "", 48) : [],
            paragraphs: Array.from({length: rows.length > 0 ? 4 : 9}, (_, i) =>
                root.wrapped(`${root.sentences[(page + i) % root.sentences.length]} ${root.sentences[(page * 2 + i * 3 + 1) % root.sentences.length]}`, 88)),
            rows: rows.map(([concept, cents]) => [concept, root.amount(cents)])
                .concat(rows.length > 0 ? [["Total", root.amount(rows.reduce((sum, row) => sum + row[1], 0))]] : []),
            foot: `Referencia ${paper.id}-${String(page + 1).padStart(3, "0")} · Página ${page + 1} de ${paper.pages}`};
    }
    function text(paper) { // All of it, as Paperless would have read it
        return Array.from({length: paper.pages}, (_, page) => {
            const sheet = root.sheet(paper, page);
            return [sheet.company, sheet.title.join(" "), ...sheet.paragraphs.map(lines => lines.join(" ")), ...sheet.rows.map(row => row.join(" ")), sheet.foot]
                .filter(line => line.length > 0).join("\n");
        }).join("\n\n");
    }
    function picture(paper, page) {
        const sheet = root.sheet(paper, page), left = 60, right = root.width - 60;
        const drawn = [`<rect width='${root.width}' height='${root.height}' fill='white'/>`];
        const write = (text, x, y, size, rest) => drawn.push(`<text x='${x}' y='${y}' font-family='serif' font-size='${size}' ${rest ?? ""}>${
            text.replace(/&/g, "&amp;").replace(/</g, "&lt;")}</text>`);
        const rule = (y, opacity) => drawn.push(`<rect x='${left}' y='${y}' width='${right - left}' height='1' fill-opacity='${opacity}'/>`);
        write(sheet.company, left, 72, 20, "font-weight='bold'");
        write("Atención al cliente · 900 000 000", left, 90, 9, "fill-opacity='0.6'");
        rule(102, 0.8);
        let y = 140;
        for (const line of sheet.title) {
            write(line, left, y, 16, "font-weight='bold'");
            y += 22;
        }
        for (const lines of sheet.paragraphs) {
            for (const line of lines) {
                write(line, left, y, 11);
                y += 16;
            }
            y += 14;
        }
        sheet.rows.forEach(([concept, amount], i) => {
            const total = i === sheet.rows.length - 1 ? "font-weight='bold' " : "";
            rule(y - 14, total ? 0.8 : 0.2);
            write(concept, left, y, 11, total);
            write(amount, right, y, 11, `${total}text-anchor='end'`);
            y += 20;
        });
        write(sheet.foot, right, root.height - 40, 9, "text-anchor='end' fill-opacity='0.6'");
        return "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' width='${root.width}' height='${root.height}' viewBox='0 0 ${
            root.width} ${root.height}'>${drawn.join("")}</svg>`);
    }
}
