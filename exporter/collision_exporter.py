# Copyright (C) 2025 Malcom3D <malcom3d.gpl@gmail.com>
#
# This file is part of pbrAudio.
#
# pbrAudio is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# pbrAudio is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with pbrAudio.  If not, see <https://www.gnu.org/licenses/>.
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import sys
import bpy
import json
import hashlib
import numpy as np
import trimesh
from mathutils import Matrix
from bpy_extras.io_utils import axis_conversion
from scipy.spatial import ConvexHull
from psutil import cpu_count

from .particles_exporter import ParticlesExporter

from ..utils import frd_io

def remove_key(d, target):
    """Recursively remove a key from a nested dictionary"""
    for key in list(d):  # Copy keys so deletion is safe
        if key == target:
            del d[key]
        elif isinstance(d[key], dict):
            remove_key(d[key], target)

class CollisionExporter:
    def __init__(self, scene: bpy.types.Scene, decimals: int = 18):
        np.set_printoptions(precision=decimals, floatmode='fixed', threshold=np.inf)
        self.decimals = decimals
        self.scale_factor = 1.0  # Blender units to meters
        collision_collection = scene.pbraudio.collision_collection.name_full
        self.cache_path = f"{scene.pbraudio.cache_path}"
        if self.cache_path.startswith('//'):
            self.cache_path = f"{bpy.path.abspath(self.cache_path)}"
        os.makedirs(self.cache_path, exist_ok=True)
        self.export_path = f"{self.cache_path}/{scene.pbraudio.collision_collection.name_full}"
        os.makedirs(self.export_path, exist_ok=True)
        system = {}
        system["collection"] = scene.pbraudio.collision_collection.name_full
        system["physical_core"] = cpu_count(logical=False)
        system["process_limit"] = scene.pbraudio.process_limit
        system["sample_rate"] = scene.pbraudio.sample_rate
        system["bit_depth"] = scene.pbraudio.bit_depth.replace('BIT', '')
        system["file_format"] = scene.pbraudio.file_format
        system["fps"] = scene.render.fps
        system["fps_base"] = scene.render.fps_base
        system["subframes"] = 1
        system["total_frames"] = 1 + scene.frame_end - scene.frame_start
        system["start_frame"] = scene.frame_start
        system["end_frame"] = scene.frame_end
        system["modal_modes"] = scene.pbraudio.modal_modes
        system["collision_margin"] = scene.pbraudio.collision_margin
        system["samples_per_object"] = scene.pbraudio.samples_per_object
        system["hi_res_face2face"] = scene.pbraudio.hi_res_face2face
        system["samples_per_face"] = scene.pbraudio.samples_per_face
        system["cache_path"] = self.export_path
        system["modal_path"] = f"{self.cache_path}/modal_lib"
#        system["enable_proxy_synth"] = scene.pbraudio.enable_proxy_synth
        system["enable_proxy_synth"] = self.proxy_synth_status(scene.pbraudio.collision_collection)
        system["enable_noise_enhancement"] = scene.pbraudio.enable_noise_enhancement
        system["enable_audio_forces_postprocess"] = scene.pbraudio.enable_audio_forces_postprocess
        system["enable_synth_postprocess"] = scene.pbraudio.enable_synth_postprocess
        system["enable_trajectory_postprocess"] = scene.pbraudio.enable_trajectory_postprocess
        system["debug"] = True
        self.config = {}
        self.config["system"] = system
        self.config["storage"] = self.get_storage_config(scene)

        if scene.pbraudio.enable_trajectory_postprocess:
            self.config["trajectory_postprocess"] = self.get_trajectory_postprocess(scene)

        if scene.pbraudio.enable_audio_forces_postprocess:
            self.config["audio_forces_postprocess"] = self.get_audio_forces_postprocess(scene)

#        if scene.pbraudio.enable_proxy_synth:
#            self.config["enable_proxy_synth"] = self.get_proxy_synth(scene)

        if scene.pbraudio.enable_synth_postprocess:
            self.config["synth_postprocess"] = self.get_synth_postprocess(scene)

        self.objects = []
        self.not_valid = []
        self.obj_idx = 0
        self.particles = []
        self.particle_idx = 0

    def proxy_synth_status(self, collision_collection):
        """Get proxy synth status enable/disable""" 
        proxy_synth = False
        for obj in collision_collection.all_objects.values():
            if int(obj.pbraudio.proxy_type) in [0,1,2]:
                proxy_synth = True
        return proxy_synth

    def get_storage_config(self, scene):
        """Get storage configuration""" 
        storage = {}
        storage['audio_storage'] = self.get_audiostorage_config(scene)
        storage['shared_storage'] = self.get_sharedstorage_config(scene)
        storage['klepto_storage'] = self.get_kleptostorage_config(scene)

        return storage

    def get_audiostorage_config(self, scene):
        """Get audio storage configuration""" 
        audio_storage = {}
        audio_storage['chunk_size_samples'] = scene.pbraudiostorage.chunk_size_samples
        audio_storage['backend'] = scene.pbraudiostorage.backend
        if scene.pbraudiostorage.backend == 'blosc2':
            audio_storage['root_path'] = f"{self.cache_path}/{scene.pbraudiostorage.root_path}"
            audio_storage['blosc2_codec'] = scene.pbraudiostorage.blosc2_codec
            audio_storage['blosc2_clevel'] = scene.pbraudiostorage.blosc2_clevel
            audio_storage['blosc2_filters'] = [item.filter_type for item in scene.pbraudiostorage_blosc2_filters]
            audio_storage['blosc2_cparams_threads'] = scene.pbraudiostorage.blosc2_cparams_threads
            audio_storage['blosc2_dparams_threads'] = scene.pbraudiostorage.blosc2_dparams_threads
        elif scene.pbraudiostorage.backend == 'zarr':
            audio_storage['zarr_store_kwargs'] = scene.pbraudiostorage.zarr_store_kwargs
            
        return audio_storage

    def get_sharedstorage_config(self, scene):
        """Get shared storage configuration""" 
        shared_storage = {}
        shared_storage["shared_path"] = f"{self.cache_path}/{scene.pbraudio_shared_storage.shared_path}"

        return shared_storage

    def get_kleptostorage_config(self, scene):
        """Get klepto storage configuration""" 
        klepto_storage = {}
        klepto_storage['root_path'] = f"{self.export_path}/{scene.pbraudio_klepto_storage.klepto_path}"
        klepto_storage['archive_kind'] = scene.pbraudio_klepto_storage.klepto_archive_kind
        klepto_storage['cached'] = scene.pbraudio_klepto_storage.klepto_cached
        klepto_storage['compress'] = scene.pbraudio_klepto_storage.klepto_compress
        klepto_storage['use_numba_packing'] = scene.pbraudio_klepto_storage.klepto_use_numba_packing
        klepto_storage['numba_min_bytes'] = 1 << scene.pbraudio_klepto_storage.klepto_numba_min_bytes
        klepto_storage['fsync'] = scene.pbraudio_klepto_storage.klepto_fsync

        return klepto_storage

    def get_trajectory_postprocess(self, scene):
        trajectory_postprocess = {}
        trajectory_postprocess['bounce_threshold'] = scene.pbraudio.bounce_threshold
        trajectory_postprocess['correction_strength'] = scene.pbraudio.correction_strength
        trajectory_postprocess['smoothing_sigma'] = scene.pbraudio.smoothing_sigma
        trajectory_postprocess['min_contact_duration'] = scene.pbraudio.min_contact_duration
        trajectory_postprocess['max_velocity_change'] = scene.pbraudio.max_velocity_change
        trajectory_postprocess['max_angular_velocity'] = scene.pbraudio.max_angular_velocity
        return trajectory_postprocess

    def get_synth_postprocess(self, scene):
        postprocess = {}
        postprocess['dynamic_denoise_enabled'] = scene.pbraudio.synth_postprocess_dynamic_denoise_enabled
        postprocess['noise_gate_threshold_db'] = scene.pbraudio.synth_postprocess_noise_gate_threshold_db
        postprocess['noise_floor_estimate_db'] = scene.pbraudio.synth_postprocess_noise_floor_estimate_db
        postprocess['spectral_reduction_strength'] = scene.pbraudio.synth_postprocess_spectral_reduction_strength
        postprocess['temporal_smoothing_window'] = scene.pbraudio.synth_postprocess_temporal_smoothing_window
        postprocess['force_reference_weight'] = scene.pbraudio.synth_postprocess_force_reference_weight
        postprocess['min_force_threshold'] = scene.pbraudio.synth_postprocess_min_force_threshold
        postprocess['smoothing_enabled'] = scene.pbraudio.synth_postprocess_smoothing_enabled
        postprocess['smoothing_window_ms'] = scene.pbraudio.synth_postprocess_smoothing_window_ms
        postprocess['adaptive_smoothing'] = scene.pbraudio.synth_postprocess_adaptive_smoothing
        postprocess['phase_align_enabled'] = scene.pbraudio.synth_postprocess_phase_align_enabled
        postprocess['crossfade_samples'] = scene.pbraudio.synth_postprocess_crossfade_samples
        postprocess['target_rms'] = scene.pbraudio.synth_postprocess_target_rms
        postprocess['max_gain_db'] = scene.pbraudio.synth_postprocess_max_gain_db
        postprocess['dynamic_range_compression'] = scene.pbraudio.synth_postprocess_dynamic_range_compression
        postprocess['blend_enabled'] = scene.pbraudio.synth_postprocess_blend_enabled
        postprocess['dry_wet_mix'] = scene.pbraudio.synth_postprocess_dry_wet_mix
        postprocess['normalize_output'] = scene.pbraudio.synth_postprocess_normalize_output
        return postprocess

    def get_audio_forces_postprocess(self, scene):
        postprocess = {}
        postprocess['enable_dc_blocker'] = scene.pbraudio.enable_dc_blocker
        postprocess['dc_blocker_alpha'] = scene.pbraudio.dc_blocker_alpha
        postprocess['enable_noise_gate'] = scene.pbraudio.enable_noise_gate
        postprocess['gate_threshold_db'] = scene.pbraudio.gate_threshold_db
        postprocess['gate_attack_ms'] = scene.pbraudio.gate_attack_ms
        postprocess['gate_release_ms'] = scene.pbraudio.gate_release_ms
        postprocess['gate_hold_ms'] = scene.pbraudio.gate_hold_ms
        postprocess['enable_temporal_smoothing'] = scene.pbraudio.enable_temporal_smoothing
        postprocess['temporal_smoothing_window'] = scene.pbraudio.temporal_smoothing_window
        postprocess['enable_spectral_noise_reduction'] = scene.pbraudio.enable_spectral_noise_reduction
        postprocess['spectral_fft_size'] = scene.pbraudio.spectral_fft_size
        postprocess['spectral_hop_size'] = scene.pbraudio.spectral_hop_size
        postprocess['spectral_noise_floor_db'] = scene.pbraudio.spectral_noise_floor_db
        postprocess['spectral_reduction_strength'] = scene.pbraudio.spectral_reduction_strength
        postprocess['spectral_smoothing'] = scene.pbraudio.spectral_smoothing
        postprocess['enable_envelope_shaping'] = scene.pbraudio.enable_envelope_shaping
        postprocess['envelope_attack_ms'] = scene.pbraudio.envelope_attack_ms
        postprocess['envelope_release_ms'] = scene.pbraudio.envelope_release_ms
        postprocess['envelope_smoothing'] = scene.pbraudio.envelope_smoothing
        postprocess['enable_gaussian_adaptive_smoothing'] = scene.pbraudio.enable_gaussian_adaptive_smoothing
        postprocess['gaussian_sigma_min'] = scene.pbraudio.gaussian_sigma_min
        postprocess['gaussian_sigma_max'] = scene.pbraudio.gaussian_sigma_max
        postprocess['gaussian_force_threshold'] = scene.pbraudio.gaussian_force_threshold
        return postprocess

    def get_from_previous(self, node):
        scene = bpy.context.scene
        pbraudiorender = bpy.context.scene.pbraudiorender
        bands_per_octave = pbraudiorender.bands_per_octave 
        if pbraudiorender.enable_frequencies_range_set:
            freq_min = pbraudiorender.lowest_frequency
            freq_max = pbraudiorender.higher_frequency
        else:
            freq_min = 5
            freq_max = scene.pbraudio.sample_rate / 2

        acoustic_dict = {}
        # get inputs
        inputs = node.inputs.keys()
        for in_idx in inputs:
            if node.inputs[in_idx].is_linked:
                previous_acoustic_dict = self.get_from_previous(node.inputs[in_idx].links[0].from_node)
                if previous_acoustic_dict['type'] == 'AcousticShader':
                    # Failure Stress
                    previous_acoustic_dict['failure_stress'] = self._compute_failure_stress(previous_acoustic_dict['young_modulus'], previous_acoustic_dict['poisson_ratio'], previous_acoustic_dict['roughness'])
                    acoustic_dict = {**acoustic_dict, **previous_acoustic_dict}
                elif previous_acoustic_dict['type'] == 'AcousticProperties':
                    acoustic_dict['acoustic_properties'] = previous_acoustic_dict
#                elif previous_acoustic_dict['type'] == 'FrequencyResponse':
#                    quantity_type = 'magnitude'
#                    if in_idx in ['absorption', 'transmission', 'reflection', 'scattering']:
#                        quantity_type = 'coefficients'
#                    desired_points, _ = frd_io.generate_bands(freq_min, freq_max, bands_per_octave)
#                    freq_resp_file = previous_acoustic_dict['response_filepath']
#                    if os.path.exists(freq_resp_file):
#                        freqs, mags, phases = frd_io.parse_frd_file(freq_resp_file)
#                        acoustic_dict[in_idx] = {"frequencies": freqs.tolist(), quantity_type: mags.tolist(), 'phases': phases.tolist()}
#
#            elif not node.inputs[in_idx].is_linked:
#                if node.pbraudio_type == 'AcousticProperties':
#                    quantity_type = 'magnitude'
#                    if in_idx in ['absorption', 'transmission', 'reflection', 'scattering']:
#                        quantity_type = 'coefficients'
#                    delta_f = (freq_max - freq_min)/4
#                    freqs = [freq_min, freq_min + delta_f, freq_min + 2*delta_f, freq_max - delta_f, freq_max]
#                    mag = node.inputs[in_idx].default_value
#                    mags = [mag for _ in range(5)]
#                    phases = []
#                    acoustic_dict[in_idx] = {"frequencies": freqs, quantity_type: mags, 'phases': phases}

        for property in node.bl_rna.properties.keys():
            if property.startswith('pbraudio_'):
                node_property = "node." + property
                acoustic_value = eval(node_property)
                if 'young_modulus' in property:
                    acoustic_value *= 1E9
                elif 'damping' in property:
                    acoustic_value *= 0.01
                acoustic_dict[property.replace('pbraudio_', '')] = acoustic_value

        return acoustic_dict

    def get_acoustic_properties_from_material(self, obj):
        """Get acoustic properties from the acoustic material node chain"""

        acoustic_shader = {}
        if obj.pbraudio.nodetree is not None:
            nodetree = obj.pbraudio.nodetree
            for key in nodetree.nodes.keys():
                if nodetree.nodes[key].pbraudio_type == 'MaterialOutput':
                    output_node = nodetree.nodes[key]
                    acoustic_shader = self.get_from_previous(output_node)
        else:
            acoustic_shader['sound_speed'] = 5000.0
            acoustic_shader['young_modulus'] = 0.005
            acoustic_shader['poisson_ratio'] = 0.46
            acoustic_shader['density'] = 800
            acoustic_shader['damping'] = 5
            acoustic_shader['friction'] = 0.5
            acoustic_shader['roughness'] = 0.4
            acoustic_shader['low_frequency'] = 5.0
            acoustic_shader['high_frequency'] = self.config["system"]["sample_rate"]/2
                    
        remove_key(acoustic_shader, "type")
        return acoustic_shader

    def _compute_failure_stress(self, young_modulus: float, poisson_ratio: float, roughness: float = None):
        """
        Approximate the failure stress (Pa) from material physical parameters.
        The failure stress is the maximum stress a material can withstand before fracture.
        """
        if poisson_ratio < 0.2:
            failure_strain = 0.001      # very brittle
        elif poisson_ratio < 0.3:
            failure_strain = 0.003      # brittle
        elif poisson_ratio < 0.4:
            failure_strain = 0.01       # moderate ductility
        else:
            failure_strain = 0.05       # ductile (e.g., rubber-like)

        # Clamp roughness to [0, 1] and apply a linear scale factor 1.0–1.5
        roughness_factor = 1.0 + 0.5 * max(0.0, min(1.0, roughness))
        failure_strain *= roughness_factor

        # Failure stress = E * failure_strain
        return young_modulus * failure_strain

    def triangulate_mesh(self, mesh):
        """Triangulate the mesh using bmesh"""
        import bmesh
        
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.to_mesh(mesh)
        bm.free()
        mesh.corner_normals
        
    def get_world_matrix(self, obj):
        """Get world matrix including rotation and location"""
        return obj.matrix_world

    def export_pose(self, obj, frame_number):
        """Export mesh data for a single frame"""
        # Set current frame
        bpy.context.scene.frame_set(frame_number)
        
        # Get evaluated object (for modifiers and animation)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
#        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        
        # Triangulate if needed
        if len(mesh.polygons) > 0 and any(len(p.vertices) > 3 for p in mesh.polygons):
            self.triangulate_mesh(mesh)
        
        # Get world matrix
        world_matrix = self.get_world_matrix(eval_obj)
#        world_matrix = self.get_world_matrix(obj)
                
        # Get center position and rotation
        location = list([world_matrix.translation.x * self.scale_factor, world_matrix.translation.y * self.scale_factor, world_matrix.translation.z * self.scale_factor])

        # Extract rotation matrix (3x3)
        rotation = list([eval_obj.rotation_euler.x, eval_obj.rotation_euler.y, eval_obj.rotation_euler.z])
#        rotation = list([obj.rotation_euler.x, obj.rotation_euler.y, obj.rotation_euler.z])
        
        # Extract fracture data
        fractured = False
        if hasattr(obj.animation_data, 'action'):
            action_name = obj.animation_data.action.name
            for action in bpy.data.actions[action_name].fcurves.values():
                if 'fractured' in action.data_path:
                    for keyframe in action.keyframe_points:
                        if keyframe.co[1] == 1:
                            fractured = keyframe.co[0]

        # Clean up
        eval_obj.to_mesh_clear()
#        obj.to_mesh_clear()
        
        return {
            'location': location,
            'rotation': rotation,
            'fractured': fractured
        }
    
    def export_frame(self, obj, frame_number):
        """Export mesh data for a single frame"""
        # Set current frame
        bpy.context.scene.frame_set(frame_number)
        
        # Get evaluated object (for modifiers and animation)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()
#        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
        
        # Triangulate if needed
        if len(mesh.polygons) > 0 and any(len(p.vertices) > 3 for p in mesh.polygons):
            self.triangulate_mesh(mesh)
        
        # Get world matrix
        world_matrix = self.get_world_matrix(eval_obj)
#        world_matrix = self.get_world_matrix(obj)
        
        # Get vertices in world coordinates (meters)
        vertices = np.zeros((len(mesh.vertices), 3), dtype=np.float32)
        for i, vert in enumerate(mesh.vertices):
            world_co = world_matrix @ vert.co
            vertices[i] = [world_co.x * self.scale_factor, 
                          world_co.y * self.scale_factor, 
                          world_co.z * self.scale_factor]
        
        # Get vertex normals in world space
        normals = np.zeros((len(mesh.vertices), 3), dtype=np.float32)
        mesh.corner_normals
        for i, vert in enumerate(mesh.vertices):
            normals[i] = world_matrix.to_3x3() @ vert.normal

        # Get faces (triangles)
        faces = []
        for poly in mesh.polygons:
            if len(poly.vertices) == 3:
                faces.append(poly.vertices)
            elif len(poly.vertices) > 3:
                # Should already be triangulated, but handle just in case
                for i in range(1, len(poly.vertices) - 1):
                    faces.append([poly.vertices[0], poly.vertices[i], poly.vertices[i + 1]])
        
        faces = np.array(faces, dtype=np.int32) if faces else np.zeros((0, 3), dtype=np.int32)

        # Clean up
        eval_obj.to_mesh_clear()
#        obj.to_mesh_clear()
        
        # Round to specified decimals
        if self.decimals is not None:
            vertices = np.round(vertices, self.decimals)
            normals = np.round(normals, self.decimals)

        name = obj.name_full.replace('.', '_')
        quest_mesh = trimesh.Trimesh(vertices=vertices, vertex_normals=normals, faces=faces)
        if not quest_mesh.is_volume and self.to_add(name):
            bpy.ops.object.mode_set(mode = 'EDIT')
            bpy.ops.mesh.face_make_planar()
            bpy.ops.mesh.vert_connect_nonplanar()
            bpy.ops.mesh.vert_connect_concave()
            bpy.ops.object.mode_set(mode = 'OBJECT')
            quest_mesh.fix_normals()
            quest_mesh.fill_holes()
            quest_mesh = quest_mesh.process(validate=True)
            if not quest_mesh.is_volume:
                print(f"ERROR: cannot fix manifold/watertight of {obj.name} at frame {frame_number}.")
                print(f"ERROR: please try with Select -> Select All by trait -> Non Manifold, and then Mesh -> Merge -> By Distance.")
                print(f"{obj.name_full} is empty mesh:", quest_mesh.is_empty)
                print(f"{obj.name_full} is faces convex:", quest_mesh.is_convex)
                print(f"{obj.name_full} is winding consistent:", quest_mesh.is_winding_consistent)
                print(f"{obj.name_full} is mesh watertight:", quest_mesh.is_watertight)
                print(f"{obj.name_full} is mesh volumetric:", quest_mesh.is_volume)
                self.not_valid.append(name)
            else:
                vertices = quest_mesh.vertices
                normals = quest_mesh.vertex_normals
                faces = quest_mesh.faces
#        else:
#            print(f'{obj.name} mesh at frame {frame_number} do not need fixing')

        return {
            'vertices': vertices,
            'normals': normals,
            'faces': faces,
        }

    def to_add(self, name):
        # do not add if obj.name is in self.not_valid
        to_be_added = True
        for nv_idx in range(len(self.not_valid)):
            if name == self.not_valid[nv_idx]:
                to_be_added = False
        return to_be_added

    def compute_object_hash(self, obj):
        """Compute a unique hash of the object"""
        scene = bpy.context.scene
        hash_input = []

        # Include object name
        hash_input.append(obj.name)

        # Include relative object shape geometry
        current_frame = scene.frame_current
        scene.frame_set(1)
        # Get evaluated object (for modifiers and animation)
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        mesh = eval_obj.to_mesh()

        verts_local = np.zeros((len(mesh.vertices), 3), dtype=np.float32)
        for i, vert in enumerate(mesh.vertices):
            co = vert.co
            verts_local[i] = [co.x * self.scale_factor, co.y * self.scale_factor, co.z * self.scale_factor]

        eval_obj.to_mesh_clear()
        scene.frame_set(current_frame)

        hash_input.append(verts_local.tolist())
 
        # Include acoustic shader
        acoustic_shader = self.get_acoustic_properties_from_material(obj)
        # remove collision specific properties from acoustic shader
        remove_key(acoustic_shader, "failure_stress")
        hash_input.append(acoustic_shader)

        # Include pbrAudio properties that affect hash
        hash_input.append(str(obj.pbraudio.ground))
        hash_input.append(str(obj.pbraudio.proxy))
        hash_input.append(str(obj.pbraudio.proxy_type))
        hash_input.append(str(obj.pbraudio.resonance_modes))

        # Create hash
        hash_str = json.dumps(hash_input, sort_keys=True)
        return hashlib.sha256(hash_str.encode()).hexdigest()

    def export_animation(self, obj, start_frame=None, end_frame=None):
        """Export animation sequence"""

        # Early exit if obj is not a mesh
        if not obj.type == 'MESH':
            return

        obj.select_set(True)
        obj.pbraudio.hash = self.compute_object_hash(obj)
        name = obj.name_full.replace('.', '_')
        
        os.makedirs(f"{self.export_path}/data/pose", exist_ok=True)
        os.makedirs(f"{self.export_path}/data/{name}", exist_ok=True)
        scene = bpy.context.scene

        if start_frame is None:
            start_frame = scene.frame_current
        if end_frame is None:
            end_frame = start_frame

        # If do not own acoustic shader export only particles if exist
        if obj.pbraudio.nodetree == None and not obj.particle_systems.values() == []:
            self.export_particle_systems(obj, start_frame, end_frame)
            return

        frame_data = {}
        fractured = False
        location, rotation = ([] for _ in range(2))
        total_frames = 0
        for frame in range(start_frame, end_frame + 1):
            scene.frame_float = frame
            bpy.context.view_layer.update()
            frame_result = self.export_pose(obj, frame)
            location.append(frame_result['location'])
            rotation.append(frame_result['rotation'])

            if not frame_result['fractured'] == False:
                frame_result['fractured'] -= start_frame
                fractured = frame_result['fractured']

        location = np.round(np.array(location), self.decimals)
        rotation = np.round(np.array(rotation), self.decimals)
        output_pose = os.path.join(self.export_path, f"data/pose/{name}.npz")

        object = {}
        object["idx"] = self.obj_idx
        object["name"] = name
        object["hash"] = obj.pbraudio.hash
        object["obj_path"] = f"{self.export_path}/data/{name}"
        object["pose_path"] = f"{self.export_path}/data/pose"
        object["proxy_type"] = False
        if obj.pbraudio.proxy:
            object["proxy_type"] = int(obj.pbraudio.proxy_type)

        # verify is not static
        if not np.all(location == location[0]) or not np.all(rotation == rotation[0]):
            object["static"] = False
            print(f"{obj.name} is not static...")
#            print(f"Exporting pose for {obj.name} to {output_pose}...")
            np.savez_compressed(output_pose, location=location, rotation=rotation)

            print(f"Exporting {obj.name} in {self.export_path}/data/{name}...")
            for frame in range(start_frame, end_frame + 1):
                scene.frame_float = frame
                bpy.context.view_layer.update()
                frame_result = self.export_frame(obj, frame)
            
                # Store each component separately for easy access
                frame_data['vertices'] = frame_result['vertices']
                frame_data['normals'] = frame_result['normals']
                frame_data['faces'] = frame_result['faces']

#                # Determine if an object should be replaced with an ellipsoidal proxy
#                if frame == start_frame and obj.pbraudio.proxy and scene.pbraudio.enable_small_proxy:
#                    proxy_type_replace = self._should_replace_with_proxy(scene, frame_data['vertices'])
#                    if proxy_type_replace is not False:
#                        object["proxy_type"] = proxy_type_replace

                # Save to npz
                output_file = os.path.join(self.export_path, f"data/{name}/{name}_{frame:05d}.npz")
                np.savez_compressed(output_file, **frame_data)
        else:
            object["static"] = True
            print(f"{obj.name} is static...")
            print(f"Exporting pose for {obj.name} to {output_pose}...")
            np.savez_compressed(output_pose, location=location[0], rotation=rotation[0])            
            print(f"Exporting {obj.name} in {self.export_path}/data/{name}...")
            frame_result = self.export_frame(obj, start_frame)

            # Store each component separately for easy access
            frame_data[f'vertices'] = frame_result['vertices']
            frame_data[f'normals'] = frame_result['normals']
            frame_data[f'faces'] = frame_result['faces']

#            # Determine if an object should be replaced with an ellipsoidal proxy
#            if obj.pbraudio.proxy and scene.pbraudio.enable_small_proxy:
#                proxy_type_replace = self._should_replace_with_proxy(scene, frame_data['vertices'])
#                if proxy_type_replace is not False:
#                    object["proxy_type"] = proxy_type_replace

            # Save to npz
            output_file = os.path.join(self.export_path, f"data/{name}/{name}.npz")
            np.savez_compressed(output_file, **frame_data)

        object["stochastic_variation"] = obj.pbraudio.stochastic_variation
        object["ground"] = obj.pbraudio.ground

        object["resonance"] = obj.pbraudio.resonance
        object["resonance_modes"] = obj.pbraudio.resonance_modes

        connected = []
        if obj.pbraudio.connected:
            for item in obj.pbraudio_connected.values():
                connected.append([item.connected_object.replace('.', '_'), item.connected_value/10])
        if len(connected) == 0:
            connected = False
        object["connected"] = connected

        object['is_shard'] = False
        object['fractured'] = fractured
        shard = []
        if not fractured == False:
            for item in obj.pbraudio_shard.values():
                shard.append(item.shard_object.replace('.', '_'))
        if len(shard) == 0:
            shard = False
        object["shard"] = shard

        # Get acoustic properties from material
        acoustic_shader = self.get_acoustic_properties_from_material(obj)

        object["acoustic_shader"] = acoustic_shader

#        print(f"to_add: {self.to_add(name)} object: {name} not_valid: {self.not_valid}")

        if self.to_add(name):
            self.objects.append(object)
            self.obj_idx += 1
        obj.select_set(False)            

        # Export particle systems owned by object
        if not obj.particle_systems.values() == []:
            self.export_particle_systems(obj, start_frame, end_frame)

    def _should_replace_with_proxy(self, scene, vertices: np.ndarray) -> bool:
        """
        Determine if an object should be replaced with an ellipsoidal proxy.

        Criteria:
        - Maximum dimension < proxy_size_threshold
        """
        # Avoid to proxy mesh with less than 7 vertices
        # Avoid to proxy mesh with less than 4 vertices that are not manifold/watertight or not volume (trimesh.is_volume) or volume == 0 [pass faces to _should_replace_with_proxy]
        if vertices.shape[0] <= 6:
            return False

        # Compute bounding box dimensions
        min_coords = np.min(vertices, axis=0)
        max_coords = np.max(vertices, axis=0)
        dimensions = max_coords - min_coords
        max_dimension = np.max(dimensions)

        # Check if object is small enough
        if max_dimension < scene.pbraudio.proxy_size_threshold:
            # Also compute volume ratio to avoid replacing flat/long objects
            # that might have one dimension large but are still small in volume
            volume = self._compute_volume(vertices)
            bounding_box_volume = np.prod(dimensions)

            if bounding_box_volume > 0:
                volume_ratio = volume / bounding_box_volume
                # Replace if object fills reasonable portion of bounding box
                # (avoids replacing thin shells or sparse point clouds)
                if volume_ratio > 0.1:
                    if scene.pbraudio.proxy_size_threshold > max_dimension > (scene.pbraudio.proxy_size_threshold * 0.8):
                        return 2
                    elif (0.8 * scene.pbraudio.proxy_size_threshold) > max_dimension > (scene.pbraudio.proxy_size_threshold * 0.5):
                        return 1
                    elif (0.5 * scene.pbraudio.proxy_size_threshold) > max_dimension:
                        return 0

        return False

    def _compute_volume(self, vertices: np.ndarray) -> float:
        """Estimate volume from vertex cloud using convex hull."""
        if len(vertices) < 4:
            return 0.0

        try:
            hull = ConvexHull(vertices)
            return hull.volume
        except:
            # Fallback: approximate as bounding box volume / 2
            min_coords = np.min(vertices, axis=0)
            max_coords = np.max(vertices, axis=0)
            dimensions = max_coords - min_coords
            return np.prod(dimensions) / 2.0

    def save_config(self):
        # remove invalid objects and replace object name with idx in connected
        for obj_idx in range(len(self.objects)):
            connected = self.objects[obj_idx]["connected"]
            if not isinstance(connected, bool):
                for not_valid in self.not_valid:
                    for conn_idx in range(len(connected)):
                        if not_valid == connected[conn_idx][0]:
                            connected.remove(not_valid)
                            break
                for conn_idx in range(len(connected)):
                    name = connected[conn_idx][0]
                    for item in self.objects:
                        if item["name"] == name:
                            connected[conn_idx][0] = item["idx"]

        # remove invalid objects and replace object name with idx in shard
        for obj_idx in range(len(self.objects)):
            shard = self.objects[obj_idx]["shard"]
            if not isinstance(shard, bool):
                for not_valid in self.not_valid:
                    for shard_idx in range(len(shard)):
                        if not_valid == shard[shard_idx]:
                            shard.remove(not_valid)
                            break
                for shard_idx in range(len(shard)):
                    name = shard[shard_idx]
                    for item in self.objects:
                        if item["name"] == name:
                            shard[shard_idx] = item["idx"]
                            # write fracture frame to is_shard
                            item["is_shard"] = self.objects[obj_idx]["fractured"]

        # add objects to config
        self.config["objects"] = self.objects

        # add particles to config
        self.config["particles"] = self.particles

        # create config file
        config_file = f"{self.export_path}/config.json"
        js = json.dumps(self.config, indent=2, separators=(',', ': '))
        with open(config_file, 'w+') as json_file:
            json_file.write(js)

    def export_particle_systems(self, obj: bpy.types.Object, start_frame: int = None, end_frame: int = None):
        """
        Export all particle systems on an object.
        
        Args:
            obj: The object with particle systems
            start_frame: First frame to export
            end_frame: Last frame to export
        """
        scene = bpy.context.scene
        
        if not obj.particle_systems:
            return

        if start_frame is None:
            start_frame = scene.frame_start
        if end_frame is None:
            end_frame = scene.frame_end
        
        # Create output directory for particles
        particle_path = os.path.join(self.export_path, "data", "particles")
        os.makedirs(particle_path, exist_ok=True)
        
        # Create particle exporter
        particles_exporter = ParticlesExporter(scene=scene, decimals=self.decimals)
        
        # Export each particle system
        for psys in obj.particle_systems:
            # Use per-material splitting for collection rendering
            particle_config = particles_exporter.export_particle_system_by_material(
                obj, self.particle_idx, psys, particle_path, start_frame, end_frame
            )
            
            # If the particle system has multiple materials, create separate configs
            if 'materials' in particle_config:
                # Remove the materials key from the main config
                materials = particle_config.pop('materials')
                
                # Keep the first material as the default
                self.particles.append(particle_config)
                self.particle_idx += 1
                
                # Create separate configs for additional materials
                for mat_name, mat_data in materials.items():
                    # Skip the first material (already added)
                    if mat_name == list(materials.keys())[0]:
                        continue
                    
                    # Create a copy of the particle config
                    material_config = dict(particle_config)
                    material_config['idx'] = self.particle_idx
                    material_config['name'] = f"{particle_config['name']}_{mat_name.replace('.', '_')}"
                    material_config['acoustic_shader'] = mat_data['acoustic_shader']
                    
                    self.particles.append(material_config)
                    self.particle_idx += 1
            else:
                self.particles.append(particle_config)
                self.particle_idx += 1
