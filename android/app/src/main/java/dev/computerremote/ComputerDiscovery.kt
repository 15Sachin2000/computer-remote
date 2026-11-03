package dev.computerremote
import android.content.Context
import android.net.nsd.NsdManager
import android.net.nsd.NsdServiceInfo
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/** Called on the network worker only. Discovery never replaces TLS pin verification. */
@Suppress("DEPRECATION")
class ComputerDiscovery(context:Context){
 private val manager=context.getSystemService(Context.NSD_SERVICE) as NsdManager
 fun find(pin:String):String?{
  val done=CountDownLatch(1);val resolving=AtomicBoolean(false);var result:String?=null
  val listener=object:NsdManager.DiscoveryListener{
   override fun onDiscoveryStarted(type:String){}
   override fun onDiscoveryStopped(type:String){}
   override fun onStartDiscoveryFailed(type:String,error:Int){done.countDown()}
   override fun onStopDiscoveryFailed(type:String,error:Int){}
   override fun onServiceLost(service:NsdServiceInfo){}
   override fun onServiceFound(service:NsdServiceInfo){
    if(!service.serviceName.contains(pin.take(12),ignoreCase=true)||!resolving.compareAndSet(false,true))return
    runCatching{manager.resolveService(service,object:NsdManager.ResolveListener{
     override fun onResolveFailed(info:NsdServiceInfo,error:Int){resolving.set(false)}
     override fun onServiceResolved(info:NsdServiceInfo){
      val advertised=info.attributes["fp"]?.toString(Charsets.UTF_8)
      val host=info.host?.hostAddress
      if(advertised.equals(pin,ignoreCase=true)&&host!=null&&!host.contains(':')&&info.port in 1..65535){result="$host:${info.port}";done.countDown()}
      else resolving.set(false)
     }
    })}.onFailure{resolving.set(false)}
   }
  }
  try{manager.discoverServices("_computerremote._tcp.",NsdManager.PROTOCOL_DNS_SD,listener);done.await(4,TimeUnit.SECONDS)}
  catch(_:Exception){}
  finally{runCatching{manager.stopServiceDiscovery(listener)}}
  return result
 }
}
