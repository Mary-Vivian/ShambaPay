import csv
import io

from django.http import HttpResponse


def csv_response(filename, header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    resp = HttpResponse(buf.getvalue(), content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp


def statement_csv(st):
    rows = [["", "opening_balance", "", "", f"{st['opening_balance']:.2f}"]]
    for row in st["rows"]:
        e = row["entry"]
        rows.append(
            [e.entry_date.isoformat(), e.entry_type, e.note or e.ref_type, f"{e.amount:.2f}", f"{row['running_balance']:.2f}"]
        )
    rows.append(["", "closing_balance", "", "", f"{st['closing_balance']:.2f}"])
    f = st["farmer"]
    return csv_response(
        f"{f.farmer_code}-statement-{st['start']}-{st['end']}.csv",
        ["date", "type", "reference", "amount_kes", "balance_kes"],
        rows,
    )
