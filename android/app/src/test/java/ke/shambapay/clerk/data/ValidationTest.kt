package ke.shambapay.clerk.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ValidationTest {
    @Test
    fun normalizesKenyanPhonesLikeTheApi() {
        assertEquals("254712345678", Validation.normalizePhone("0712 345 678"))
        assertEquals("254112345678", Validation.normalizePhone("+254-112-345-678"))
        assertEquals("254712345678", Validation.normalizePhone("712345678"))
        assertNull(Validation.normalizePhone("0612345678"))
        assertNull(Validation.normalizePhone("07123"))
    }

    @Test
    fun formNeedsNameIdPhoneCountyAndConsent() {
        val empty = FarmerForm().errors()
        assertTrue(empty.keys.containsAll(listOf("fullName", "nationalId", "phone", "county", "consentData")))
        val ok = FarmerForm(fullName = "Njeri", nationalId = "3123 4567", phone = "0722555111", county = "Murang'a", consentData = true)
        assertEquals(emptyMap<String, String>(), ok.errors())
        assertTrue("farmSizeAcres" in ok.copy(farmSizeAcres = "big").errors())
    }

    @Test
    fun serverAddressGetsSchemeAndApiPath() {
        val live = "https://shambapay-api.onrender.com/api/v1/"
        assertEquals(live, Validation.normalizeApiUrl("shambapay-api.onrender.com"))
        assertEquals(live, Validation.normalizeApiUrl(" https://shambapay-api.onrender.com/api/v1 "))
        assertEquals(live, Validation.normalizeApiUrl("Https://Shambapay-api.onrender.com/"))
        assertEquals(live, Validation.normalizeApiUrl("http://shambapay-api.onrender.com/api/v1/"))
        assertEquals(live, Validation.normalizeApiUrl("https://shambapay-api.onrender.com/api"))
        // The emulator and laptop addresses keep plain http and their port.
        assertEquals("http://10.0.2.2:8000/api/v1/", Validation.normalizeApiUrl("http://10.0.2.2:8000/api/v1/"))
        assertEquals("http://localhost:8000/api/v1/", Validation.normalizeApiUrl("http://localhost:8000"))
    }
}
