package ke.shambapay.clerk.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

class Converters {
    @TypeConverter
    fun fromState(value: SyncState): String = value.name

    @TypeConverter
    fun toState(value: String): SyncState = SyncState.valueOf(value)
}

/** Version 2: offline farmer registration (pending_farmers, farmers.clientUuid, deliveries.farmerClientUuid) and receipts at the scale (deliveries.estimatedPricePerKg). */
val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        MIGRATION_1_2_SQL.forEach(db::execSQL)
    }
}

/** Kept as data so a unit test can compare it with the schema Room generates. */
val MIGRATION_1_2_SQL = listOf(
    "ALTER TABLE `farmers` ADD COLUMN `clientUuid` TEXT",
    "ALTER TABLE `deliveries` ADD COLUMN `farmerClientUuid` TEXT",
    "ALTER TABLE `deliveries` ADD COLUMN `estimatedPricePerKg` TEXT",
    PENDING_FARMERS_CREATE_SQL,
)

const val PENDING_FARMERS_CREATE_SQL =
    "CREATE TABLE IF NOT EXISTS `pending_farmers` (`clientUuid` TEXT NOT NULL, `fullName` TEXT NOT NULL, " +
        "`nationalId` TEXT NOT NULL, `phone` TEXT NOT NULL, `village` TEXT NOT NULL, `ward` TEXT NOT NULL, " +
        "`county` TEXT NOT NULL, `farmSizeAcres` TEXT, `crops` TEXT NOT NULL, `groupName` TEXT NOT NULL, " +
        "`consentData` INTEGER NOT NULL, `consentSms` INTEGER NOT NULL, `language` TEXT NOT NULL, " +
        "`createdAtMillis` INTEGER NOT NULL, " +
        "`state` TEXT NOT NULL, `error` TEXT, `attempts` INTEGER NOT NULL, PRIMARY KEY(`clientUuid`))"

@Database(
    entities = [FarmerEntity::class, PriceEntity::class, DeliveryEntity::class, PendingFarmerEntity::class],
    version = 2,
    exportSchema = true,
)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun farmers(): FarmerDao
    abstract fun prices(): PriceDao
    abstract fun deliveries(): DeliveryDao
    abstract fun pendingFarmers(): PendingFarmerDao

    companion object {
        fun build(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "shambapay.db").addMigrations(MIGRATION_1_2).build()
    }
}
