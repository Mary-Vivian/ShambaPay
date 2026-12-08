package ke.shambapay.clerk.data

import java.math.BigDecimal
import java.math.RoundingMode
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.util.Locale

/**
 * The receipt the clerk hands over at the scale, as SMS text. Before upload it carries
 * a provisional reference and the phone's price; after upload, the server's receipt
 * number, net weight and amount. The server still sends its own SMS receipt.
 */
object Receipt {
    private fun label(slug: String) = slug.split('_').joinToString(" ") { w -> w.replaceFirstChar { it.uppercase() } }
    private fun money(v: BigDecimal) = "KES " + String.format(Locale.US, "%,.2f", v)

    fun text(d: DeliveryEntity, clerk: String?, point: String?): String {
        val gross = BigDecimal(d.grossKg)
        val tare = BigDecimal(d.tareKg)
        val net = d.netKg?.let(::BigDecimal) ?: gross.subtract(tare).setScale(2, RoundingMode.HALF_UP)
        val confirmed = d.receiptNo != null && d.amount != null
        val amount = d.amount?.let(::BigDecimal)
            ?: d.estimatedPricePerKg?.let { net.multiply(BigDecimal(it)).setScale(2, RoundingMode.HALF_UP) }
        val ref = d.receiptNo ?: "provisional ${d.clientUuid.take(8).uppercase()}"
        val whenText = runCatching {
            OffsetDateTime.parse(d.deliveredAt).format(DateTimeFormatter.ofPattern("dd/MM/yyyy HH:mm"))
        }.getOrDefault(d.deliveredAt)
        return buildString {
            appendLine("ShambaPay receipt $ref")
            appendLine("${d.farmerName}${if (d.farmerCode.isNotEmpty()) " (${d.farmerCode})" else ""}")
            appendLine(whenText + (point?.let { ", $it" } ?: ""))
            appendLine("${label(d.variety)} ${label(d.crop)}, ${label(d.grade)}".replace("  ", " ").trim())
            appendLine("Gross ${gross.toPlainString()} kg, tare ${tare.toPlainString()} kg, net ${net.toPlainString()} kg")
            if (d.dryMatterPct != null) appendLine("Dry matter ${d.dryMatterPct}%, maturity ${if (d.maturityPass == true) "pass" else "fail"}")
            if (amount != null) {
                append(if (confirmed) "Amount ${money(amount)}" else "Estimated ${money(amount)}")
                if (!confirmed && d.estimatedPricePerKg != null) append(" at ${d.estimatedPricePerKg}/kg, confirmed when uploaded")
                appendLine()
            }
            if (clerk != null) append("Clerk: $clerk")
        }.trim()
    }
}
