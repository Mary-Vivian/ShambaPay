package ke.shambapay.clerk.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters

class Converters {
    @TypeConverter
    fun fromState(value: SyncState): String = value.name

    @TypeConverter
    fun toState(value: String): SyncState = SyncState.valueOf(value)
}

@Database(entities = [FarmerEntity::class, PriceEntity::class, DeliveryEntity::class], version = 1, exportSchema = true)
@TypeConverters(Converters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun farmers(): FarmerDao
    abstract fun prices(): PriceDao
    abstract fun deliveries(): DeliveryDao

    companion object {
        fun build(context: Context): AppDatabase =
            Room.databaseBuilder(context, AppDatabase::class.java, "shambapay.db").build()
    }
}
