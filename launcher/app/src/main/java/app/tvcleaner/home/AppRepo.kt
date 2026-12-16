package app.tvcleaner.home

import android.content.Context
import android.content.Intent
import android.content.pm.ResolveInfo
import org.json.JSONArray
import org.json.JSONObject

data class AppEntry(
    val pkg: String,
    val label: String,
    val intent: Intent,
    val info: ResolveInfo,
)

object AppRepo {
    /** Apps que se pueden abrir desde la pantalla de inicio (las de TV primero, luego las normales). */
    fun load(context: Context): List<AppEntry> {
        val pm = context.packageManager
        val result = LinkedHashMap<String, AppEntry>()
        for (category in listOf(Intent.CATEGORY_LEANBACK_LAUNCHER, Intent.CATEGORY_LAUNCHER)) {
            val query = Intent(Intent.ACTION_MAIN).addCategory(category)
            for (ri in pm.queryIntentActivities(query, 0)) {
                val pkg = ri.activityInfo.packageName
                if (pkg == context.packageName || result.containsKey(pkg)) continue
                val launch = Intent(Intent.ACTION_MAIN)
                    .addCategory(category)
                    .setClassName(pkg, ri.activityInfo.name)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
                result[pkg] = AppEntry(pkg, ri.loadLabel(pm).toString(), launch, ri)
            }
        }
        return result.values.sortedBy { it.label.lowercase() }
    }

    /** Lista para el programa de PC: [{"package":..., "label":...}] */
    fun appsJson(context: Context): String {
        val arr = JSONArray()
        for (app in load(context)) {
            arr.put(JSONObject().put("package", app.pkg).put("label", app.label))
        }
        return arr.toString()
    }
}
