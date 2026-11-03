package dev.computerremote

import android.text.Editable
import android.text.TextWatcher
import android.view.View
import android.view.ViewGroup
import android.widget.*
import org.json.JSONArray

/** Searchable computer app library. Only opaque, server-discovered IDs launch. */
class AppLibraryPanel(private val ui:Ui,private val launch:(String)->Unit,refresh:()->Unit){
    private data class App(val id:String,val name:String)
    val view=ui.column()
    val search=ui.field("Search computer apps")
    val list=ListView(ui.context)
    private val status=ui.label("Loading computer apps…",13f,ui.muted)
    private val refreshButton=ui.button("Refresh"){refresh()}
    private var all=emptyList<App>()
    private var filtered=emptyList<App>()
    private val adapter=object:ArrayAdapter<String>(ui.context,android.R.layout.simple_list_item_1,mutableListOf<String>()){
        override fun getView(position:Int,convertView:View?,parent:ViewGroup):View =
            (super.getView(position,convertView,parent) as TextView).apply{
                setTextColor(ui.text);textSize=16f;minHeight=ui.dp(56)
                setPadding(ui.dp(12),ui.dp(12),ui.dp(12),ui.dp(12))
                contentDescription="Open ${getItem(position)}"
            }
    }
    init{
        ui.add(view,ui.label("Open an app",20f))
        ui.add(view,ui.label("Launch apps on your connected computer.",13f,ui.muted))
        search.contentDescription="Search computer apps";ui.add(view,search)
        val row=ui.row()
        row.addView(status,LinearLayout.LayoutParams(0,-2,1f))
        row.addView(refreshButton,LinearLayout.LayoutParams(ui.dp(88),ui.dp(48)))
        ui.add(view,row)
        list.adapter=adapter;list.isFastScrollEnabled=true;list.dividerHeight=ui.dp(1)
        list.setOnItemClickListener{_,_,position,_->filtered.getOrNull(position)?.let{launch(it.id)}}
        ui.add(view,list,0,1f)
        search.addTextChangedListener(object:TextWatcher{
            override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int){}
            override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int){filter()}
            override fun afterTextChanged(s:Editable?){}
        })
    }
    private fun filter(){
        val query=search.text.toString().trim()
        filtered=all.filter{it.name.contains(query,ignoreCase=true)}
        adapter.clear();adapter.addAll(filtered.map{it.name});adapter.notifyDataSetChanged()
        status.text=if(filtered.isEmpty())"No matching apps" else "${filtered.size} of ${all.size} apps"
    }
    fun loading(){status.text="Loading computer apps…";refreshButton.isEnabled=false;list.isEnabled=false}
    fun showApps(values:JSONArray){
        all=(0 until values.length()).mapNotNull{index->
            val item=values.optJSONObject(index)?:return@mapNotNull null
            val id=item.optString("id");val name=item.optString("name")
            if(id.matches(Regex("[0-9a-f]{32}")) && name.isNotBlank())App(id,name)else null
        }
        refreshButton.isEnabled=true;list.isEnabled=true;filter()
    }
    fun error(message:String){status.text=message;refreshButton.isEnabled=true;list.isEnabled=false}
}
