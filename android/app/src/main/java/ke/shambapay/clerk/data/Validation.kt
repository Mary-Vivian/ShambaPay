package ke.shambapay.clerk.data

import java.net.URI

/** The same rules the API applies, so most mistakes are caught on the phone, offline. */
object Validation {
    private val phoneRe = Regex("^254[17]\\d{8}$")

    /** Accepts 07…/01…, +254…, 254… or 7…/1… and returns 2547XXXXXXXX / 2541XXXXXXXX, or null. */
    fun normalizePhone(raw: String): String? {
        var digits = raw.filterNot { it.isWhitespace() || it in "-()+" }
        if (digits.startsWith("0") && digits.length == 10) digits = "254" + digits.substring(1)
        else if (digits.length == 9 && (digits[0] == '7' || digits[0] == '1')) digits = "254$digits"
        return digits.takeIf { phoneRe.matches(it) }
    }

    /** National ID: 6 to 10 digits, spaces ignored. */
    fun normalizeNationalId(raw: String): String? = raw.filterNot { it.isWhitespace() }.takeIf { Regex("^\\d{6,10}$").matches(it) }

    /** Hosts the phone may reach over plain http (see network_security_config.xml). */
    private val plainHttpHosts = setOf("10.0.2.2", "localhost")

    /**
     * Turns a typed server address into the API base URL the app calls. Adds https:// when no
     * scheme is typed, switches http to https for real servers (the phone refuses plain http to
     * them), and adds /api/v1/ when only the host was typed. Anything it cannot parse is returned
     * trimmed, for the network layer to reject with its own message.
     */
    fun normalizeApiUrl(raw: String): String {
        var s = raw.trim()
        if (s.isEmpty()) return s
        if (!s.contains("://")) s = "https://$s"
        val uri = runCatching { URI(s) }.getOrNull() ?: return s
        val host = uri.host?.lowercase() ?: return s
        val scheme = uri.scheme.lowercase().let { if (it == "http" && host !in plainHttpHosts) "https" else it }
        val port = if (uri.port != -1) ":${uri.port}" else ""
        val path = (uri.rawPath ?: "").trimEnd('/')
        val apiPath = when {
            path.isEmpty() -> "/api/v1"
            path.endsWith("/api") -> "$path/v1"
            else -> path
        }
        return "$scheme://$host$port$apiPath/"
    }
}

data class FarmerForm(
    val fullName: String = "",
    val nationalId: String = "",
    val phone: String = "",
    val village: String = "",
    val ward: String = "",
    val county: String = "",
    val farmSizeAcres: String = "",
    val crops: String = "",
    val groupName: String = "",
    val consentData: Boolean = false,
    val consentSms: Boolean = false,
    /** SMS language: "en" or "sw". */
    val language: String = "en",
) {
    /** Field name to message; empty when the form can be saved. */
    fun errors(): Map<String, String> = buildMap {
        if (fullName.isBlank()) put("fullName", "Enter the farmer's full name.")
        if (Validation.normalizeNationalId(nationalId) == null) put("nationalId", "National ID should be 6 to 10 digits.")
        if (Validation.normalizePhone(phone) == null) put("phone", "Enter a Kenyan mobile number, e.g. 0712 345 678.")
        if (county.isBlank()) put("county", "Enter the county.")
        if (farmSizeAcres.isNotBlank() && farmSizeAcres.toBigDecimalOrNull()?.let { it.signum() < 0 } != false) {
            put("farmSizeAcres", "Farm size must be a number of acres.")
        }
        if (!consentData) put("consentData", "The farmer must agree to data use before registration.")
    }

    companion object {
        fun from(p: PendingFarmerEntity) = FarmerForm(
            p.fullName, p.nationalId, p.phone, p.village, p.ward, p.county, p.farmSizeAcres ?: "", p.crops, p.groupName,
            p.consentData, p.consentSms, p.language,
        )
    }
}
