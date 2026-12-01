"""
Crea la VM gratuita (Always Free, Ampere A1) de GoGaming en Oracle Cloud y reintenta hasta que haya capacidad.

Las VM ARM gratuitas suelen dar «Out of capacity». Este script:
  1. Prepara la red si no existe: VCN `vcn-gogaming`, internet gateway, subred pública y puertos 22, 80 y 443 abiertos.
  2. Busca la imagen más reciente de Canonical Ubuntu 24.04 para ARM.
  3. Intenta crear la instancia `gogaming` (2 OCPU/12 GB y, si no cabe, 1 OCPU/6 GB) cada INTERVALO segundos.
  4. Cuando la consigue, espera a que arranque y muestra la IP pública (también la guarda en ~/.oci/gogaming-ip.txt).

Solo crea recursos Always Free. Si la instancia ya existe, no crea otra: muestra su IP y termina.

Requisitos: SDK `oci` (pip install oci) y ~/.oci/config con una API key (Perfil → API keys en la consola).
Uso:  python deploy/oracle-crear-vm.py [--intervalo 60] [--ssh-key ~/.ssh/oracle_gogaming.pub]
"""
import argparse
import os
import sys
import time
from datetime import datetime

import oci

# La consola de Windows usa cp1252 y no tiene caracteres como «→»
for flujo in (sys.stdout, sys.stderr):
    flujo.reconfigure(encoding="utf-8", errors="replace")

NOMBRE = "gogaming"
VCN_NOMBRE = "vcn-gogaming"
SHAPE = "VM.Standard.A1.Flex"
CONFIGURACIONES = [(2, 12), (1, 6)]  # (OCPU, GB), de mayor a menor
PUERTOS = [22, 80, 443]


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def preparar_red(net, compartment):
    """Devuelve el OCID de una subred pública, creando la red si hace falta (idempotente)."""
    vcns = [v for v in net.list_vcns(compartment, display_name=VCN_NOMBRE).data if v.lifecycle_state == "AVAILABLE"]
    if vcns:
        vcn = vcns[0]
        log(f"Red existente: {VCN_NOMBRE}")
    else:
        log(f"Creando la red {VCN_NOMBRE}...")
        vcn = net.create_vcn(oci.core.models.CreateVcnDetails(
            compartment_id=compartment, display_name=VCN_NOMBRE, cidr_blocks=["10.0.0.0/16"], dns_label="gogaming")).data
        vcn = oci.wait_until(net, net.get_vcn(vcn.id), "lifecycle_state", "AVAILABLE").data

    # Internet gateway y ruta por defecto
    igws = net.list_internet_gateways(compartment, vcn_id=vcn.id).data
    igw = igws[0] if igws else net.create_internet_gateway(oci.core.models.CreateInternetGatewayDetails(
        compartment_id=compartment, vcn_id=vcn.id, is_enabled=True, display_name="igw-gogaming")).data
    rt = net.get_route_table(vcn.default_route_table_id).data
    if not any(r.destination == "0.0.0.0/0" for r in rt.route_rules):
        net.update_route_table(rt.id, oci.core.models.UpdateRouteTableDetails(route_rules=rt.route_rules + [
            oci.core.models.RouteRule(destination="0.0.0.0/0", destination_type="CIDR_BLOCK", network_entity_id=igw.id)]))
        log("Ruta a Internet añadida")

    # Cortafuegos de la VCN: abrir 22, 80 y 443 desde cualquier origen
    sl = net.get_security_list(vcn.default_security_list_id).data
    abiertos = {r.tcp_options.destination_port_range.min for r in sl.ingress_security_rules
                if r.protocol == "6" and r.source == "0.0.0.0/0" and r.tcp_options and r.tcp_options.destination_port_range}
    nuevos = [oci.core.models.IngressSecurityRule(
        protocol="6", source="0.0.0.0/0", source_type="CIDR_BLOCK",
        tcp_options=oci.core.models.TcpOptions(destination_port_range=oci.core.models.PortRange(min=p, max=p)))
        for p in PUERTOS if p not in abiertos]
    if nuevos:
        net.update_security_list(sl.id, oci.core.models.UpdateSecurityListDetails(
            ingress_security_rules=sl.ingress_security_rules + nuevos,
            egress_security_rules=sl.egress_security_rules))
        log(f"Puertos abiertos en la VCN: {[n.tcp_options.destination_port_range.min for n in nuevos]}")

    subredes = [s for s in net.list_subnets(compartment, vcn_id=vcn.id).data
                if s.lifecycle_state == "AVAILABLE" and not s.prohibit_public_ip_on_vnic]
    if subredes:
        return subredes[0].id
    log("Creando la subred pública...")
    subred = net.create_subnet(oci.core.models.CreateSubnetDetails(
        compartment_id=compartment, vcn_id=vcn.id, cidr_block="10.0.0.0/24", display_name="subnet-gogaming",
        dns_label="publica", prohibit_public_ip_on_vnic=False,
        route_table_id=vcn.default_route_table_id, security_list_ids=[vcn.default_security_list_id])).data
    return oci.wait_until(net, net.get_subnet(subred.id), "lifecycle_state", "AVAILABLE").data.id


def imagen_ubuntu(compute, compartment):
    imagenes = compute.list_images(compartment, operating_system="Canonical Ubuntu", operating_system_version="24.04",
                                   shape=SHAPE, sort_by="TIMECREATED", sort_order="DESC").data
    imagenes = [i for i in imagenes if "Minimal" not in i.display_name]
    if not imagenes:
        sys.exit("No se encuentra la imagen Canonical Ubuntu 24.04 para ARM")
    log(f"Imagen: {imagenes[0].display_name}")
    return imagenes[0].id


def ip_publica(compute, net, compartment, instancia_id):
    for att in compute.list_vnic_attachments(compartment, instance_id=instancia_id).data:
        vnic = net.get_vnic(att.vnic_id).data
        if vnic.public_ip:
            return vnic.public_ip
    return None


def instancia_existente(compute, compartment):
    for i in compute.list_instances(compartment, display_name=NOMBRE).data:
        if i.lifecycle_state not in ("TERMINATED", "TERMINATING"):
            return i
    return None


def terminar(compute, net, compartment, instancia):
    instancia = oci.wait_until(compute, compute.get_instance(instancia.id), "lifecycle_state", "RUNNING",
                               max_wait_seconds=900).data
    ip = ip_publica(compute, net, compartment, instancia.id)
    with open(os.path.expanduser("~/.oci/gogaming-ip.txt"), "w") as f:
        f.write(f"{ip}\n")
    log(f"VM «{NOMBRE}» en marcha. IP pública: {ip}")
    log(f"Conéctate con: ssh -i ~/.ssh/oracle_gogaming ubuntu@{ip}")
    if os.name == "nt":
        import winsound
        for _ in range(3):
            winsound.Beep(880, 300)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--intervalo", type=int, default=60, help="segundos entre intentos (por defecto 60)")
    p.add_argument("--ssh-key", default="~/.ssh/oracle_gogaming.pub", help="clave pública SSH para el usuario ubuntu")
    args = p.parse_args()

    config = oci.config.from_file()
    oci.config.validate_config(config)
    compartment = config["tenancy"]
    reintentos = oci.retry.DEFAULT_RETRY_STRATEGY
    compute = oci.core.ComputeClient(config, retry_strategy=reintentos)
    net = oci.core.VirtualNetworkClient(config, retry_strategy=reintentos)
    identity = oci.identity.IdentityClient(config, retry_strategy=reintentos)

    with open(os.path.expanduser(args.ssh_key)) as f:
        ssh_key = f.read().strip()

    existente = instancia_existente(compute, compartment)
    if existente:
        log(f"La instancia «{NOMBRE}» ya existe ({existente.lifecycle_state}); no se crea otra.")
        return terminar(compute, net, compartment, existente)

    subred = preparar_red(net, compartment)
    imagen = imagen_ubuntu(compute, compartment)
    dominios = [ad.name for ad in identity.list_availability_domains(compartment).data]
    log(f"Availability domains: {dominios}. Reintentando cada {args.intervalo} s (Ctrl+C para parar)")

    intento = 0
    while True:
        for ad in dominios:
            for ocpus, gb in CONFIGURACIONES:
                intento += 1
                try:
                    instancia = compute.launch_instance(oci.core.models.LaunchInstanceDetails(
                        display_name=NOMBRE, compartment_id=compartment, availability_domain=ad, shape=SHAPE,
                        shape_config=oci.core.models.LaunchInstanceShapeConfigDetails(ocpus=ocpus, memory_in_gbs=gb),
                        source_details=oci.core.models.InstanceSourceViaImageDetails(image_id=imagen, boot_volume_size_in_gbs=50),
                        create_vnic_details=oci.core.models.CreateVnicDetails(subnet_id=subred, assign_public_ip=True),
                        metadata={"ssh_authorized_keys": ssh_key}),
                        # Sin reintentos del SDK: «Out of capacity» llega como 500 y el SDK lo repetiría
                        # muchas veces seguidas hasta provocar 429. El ritmo lo marca este bucle.
                        retry_strategy=oci.retry.NoneRetryStrategy()).data
                    log(f"Intento {intento}: ¡creada! ({ocpus} OCPU / {gb} GB en {ad}). Esperando a que arranque...")
                    return terminar(compute, net, compartment, instancia)
                except oci.exceptions.ServiceError as e:
                    texto = f"{e.code}: {e.message}"
                    if "capacity" in e.message.lower():
                        log(f"Intento {intento} ({ocpus} OCPU / {gb} GB): sin capacidad")
                    elif e.status == 429:
                        log(f"Intento {intento}: demasiadas peticiones, espero más")
                        time.sleep(args.intervalo * 3)
                    elif e.status == 401:
                        raise  # clave de API aún propagándose: lo gestiona el bucle de __main__
                    elif e.code == "LimitExceeded":
                        log(f"Intento {intento} ({ocpus} OCPU / {gb} GB): supera el límite gratuito, pruebo más pequeña")
                    else:
                        sys.exit(f"Error inesperado, paro para no crear nada raro -> {texto}")
                # Una petición por intervalo: dos seguidas provocan 429 (límite de peticiones de Oracle)
                time.sleep(args.intervalo)


if __name__ == "__main__":
    # Una API key recién añadida tarda unos minutos en valer para todos los servicios (401 intermitentes).
    # main() es idempotente (reutiliza la red y no duplica la instancia), así que se puede volver a empezar.
    for vuelta in range(30):
        try:
            main()
            break
        except KeyboardInterrupt:
            log("Parado por el usuario")
            break
        except oci.exceptions.ServiceError as e:
            if e.status != 401:
                raise
            log(f"Oracle aún no acepta la API key ({e.target_service}); reintento en 30 s")
            time.sleep(30)
    else:
        sys.exit("La API key sigue sin funcionar tras 15 minutos: revisa ~/.oci/config y la huella en la consola")
