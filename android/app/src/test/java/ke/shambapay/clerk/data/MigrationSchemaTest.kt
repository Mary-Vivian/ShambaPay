package ke.shambapay.clerk.data

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.boolean
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * The 1 -> 2 migration must produce exactly the tables Room expects, or the app
 * crashes on upgrade and offline deliveries on the phone are at risk. Room writes
 * the expected schema to app/schemas when the app compiles; this compares against it.
 */
class MigrationSchemaTest {
    private val schema by lazy {
        val f = File("schemas/ke.shambapay.clerk.data.AppDatabase/2.json")
        assertTrue("Room schema not found at ${f.absolutePath}; compile the app first", f.exists())
        Json.parseToJsonElement(f.readText()).jsonObject["database"]!!.jsonObject
    }

    private fun entity(name: String) =
        schema["entities"]!!.jsonArray.map { it.jsonObject }.first { it["tableName"]!!.jsonPrimitive.content == name }

    @Test
    fun pendingFarmersTableMatchesRoom() {
        val expected = entity("pending_farmers")["createSql"]!!.jsonPrimitive.content.replace("\${TABLE_NAME}", "pending_farmers")
        assertEquals(expected, PENDING_FARMERS_CREATE_SQL)
    }

    @Test
    fun addedColumnsAreNullableText() {
        for ((table, column) in listOf("farmers" to "clientUuid", "deliveries" to "farmerClientUuid", "deliveries" to "estimatedPricePerKg")) {
            val field = entity(table)["fields"]!!.jsonArray.map { it.jsonObject }.first { it["columnName"]!!.jsonPrimitive.content == column }
            assertEquals("TEXT", field["affinity"]!!.jsonPrimitive.content)
            // Newer Room versions leave "notNull" out of the schema file when it is false.
            assertEquals(false, field["notNull"]?.jsonPrimitive?.boolean ?: false)
            assertTrue(MIGRATION_1_2_SQL.contains("ALTER TABLE `$table` ADD COLUMN `$column` TEXT"))
        }
    }
}
