package app.tvcleaner.home

import android.app.AppOpsManager
import android.app.usage.UsageStatsManager
import android.content.Context
import android.os.Process

/** Apps usadas hace poco. Necesita el permiso de uso de apps, que se concede desde el PC. */
object Recents {
    @Suppress("DEPRECATION")
    fun hasAccess(ctx: Context): Boolean =
        try {
            val ops = ctx.getSystemService(Context.APP_OPS_SERVICE) as AppOpsManager
            ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), ctx.packageName) ==
                AppOpsManager.MODE_ALLOWED
        } catch (e: Exception) {
            false
        }

    fun recentPackages(ctx: Context): List<String> =
        try {
            val usm = ctx.getSystemService(Context.USAGE_STATS_SERVICE) as UsageStatsManager
            val now = System.currentTimeMillis()
            usm.queryUsageStats(UsageStatsManager.INTERVAL_DAILY, now - 7 * 24 * 3600_000L, now)
                .orEmpty()
                .filter { it.lastTimeUsed > 0 }
                .sortedByDescending { it.lastTimeUsed }
                .map { it.packageName }
                .distinct()
        } catch (e: Exception) {
            emptyList()
        }
}
