package dev.computerremote

import android.content.Context
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.content.res.ColorStateList
import android.view.Gravity
import android.view.View
import android.widget.*

class Ui(val context: Context, val light: Boolean = false) {
    val background = Color.parseColor(if (light) "#EDF2F4" else "#101925")
    val panel = Color.parseColor(if (light) "#DDE7EB" else "#1C2939")
    val text = Color.parseColor(if (light) "#152333" else "#F1F5F9")
    val muted = Color.parseColor(if (light) "#405768" else "#A5B7C9")
    val accent = Color.parseColor("#70E1C4")
    fun dp(n: Int) = (n * context.resources.displayMetrics.density).toInt()
    fun column() = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL }
    fun row() = LinearLayout(context).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
    fun label(value: String, size: Float = 14f, color: Int = text) = TextView(context).apply {
        this.text = value; textSize = size; setTextColor(color); setPadding(0, dp(5), 0, dp(5))
        if (size >= 22) typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
    }
    fun shape(color: Int = panel, radius: Int = 16) = GradientDrawable().apply { setColor(color); cornerRadius = dp(radius).toFloat() }
    fun touchShape(color:Int=panel,radius:Int=12) = RippleDrawable(
        ColorStateList.valueOf(Color.argb(55,112,225,196)),shape(color,radius),null)
    fun spinner(values:List<String>,selected:Int=0,onSelected:(Int)->Unit):Spinner = Spinner(context).apply {
        adapter=object:ArrayAdapter<String>(context,android.R.layout.simple_spinner_dropdown_item,values){
            override fun getView(position:Int,convertView:View?,parent:android.view.ViewGroup):View =
                (super.getView(position,convertView,parent) as TextView).apply{setTextColor(this@Ui.text);textSize=14f}
            override fun getDropDownView(position:Int,convertView:View?,parent:android.view.ViewGroup):View =
                (super.getDropDownView(position,convertView,parent) as TextView).apply{setTextColor(this@Ui.text);setBackgroundColor(this@Ui.background);setPadding(dp(12),dp(12),dp(12),dp(12))}
        }
        setSelection(selected)
        onItemSelectedListener=object:AdapterView.OnItemSelectedListener{
            override fun onNothingSelected(parent:AdapterView<*>?){}
            override fun onItemSelected(parent:AdapterView<*>?,view:View?,position:Int,id:Long){onSelected(position)}
        }
        background=shape(panel,10)
    }
    fun button(title: String, primary: Boolean = false, action: () -> Unit) = Button(context).apply {
        text = title; isAllCaps = false; textSize = 13f
        setTextColor(if (primary) Color.parseColor("#102B28") else this@Ui.text)
        background = touchShape(if (primary) accent else panel, 12)
        minimumHeight = dp(48); minHeight = dp(48)
        setPadding(dp(8), 0, dp(8), 0)
        setOnClickListener { action() }
    }
    fun field(hint: String, value: String = "") = EditText(context).apply {
        this.hint = hint; setText(value); setTextColor(this@Ui.text); setHintTextColor(muted)
        textSize = 16f; setSingleLine(); setPadding(dp(14), dp(12), dp(14), dp(12)); background = shape()
    }
    fun add(parent: LinearLayout, child: View, height: Int = -2, weight: Float = 0f) {
        parent.addView(child, LinearLayout.LayoutParams(-1, if (height < 0) height else dp(height), weight).apply { bottomMargin = dp(if(context.resources.configuration.screenHeightDp<500)6 else 10) })
    }
    fun buttons(parent: LinearLayout, vararg buttons: Pair<String, () -> Unit>) {
        val row = row()
        buttons.forEachIndexed { index, item ->
            row.addView(button(item.first, action = item.second), LinearLayout.LayoutParams(0, dp(48), 1f).apply { if (index > 0) leftMargin = dp(7) })
        }
        add(parent, row)
    }
}
