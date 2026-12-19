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

import io
import os
import sys
import bpy
import time
import json
import hashlib
import multiprocessing
from functools import wraps
from bpy.types import Operator

from ..utils.common import compute_collision_hash, remove_key

def _check_process_completion(scene_name, processing, process, status_file):
    """Check if the process has completed"""
    scene = bpy.data.scenes.get(scene_name)
    if not scene:
        return None  # Scene was deleted
    
    # Update UI
    for area in bpy.context.screen.areas:
        area.tag_redraw()
    
    """Check if the process has completed"""
    if not process.is_alive():
        # Process finished
        scene.pbraudio.shader_processing = False
        scene.pbraudio.collision_collection[processing] = True
        scene.pbraudio.cache_status = True
        scene.pbraudio.status_progress = 1.0
        return None
    else:
        # Update progress from status file
        if os.path.exists(status_file):
            try:
                with open(status_file, 'r') as f:
                    progress = f.read().strip()
                    if progress:
                        scene.pbraudio.status_progress = 0.5 + (float(progress) / 100)
            except:
                pass
        # Continue timer
        return 1.0

def run_async(func):
    """Decorator to run function in background process"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        # Create process
        process = multiprocessing.Process(
            target=func,
            args=args,
            kwargs=kwargs
        )
        process.start()

        # Return process object for monitoring
        return process

    return wrapper

@run_async
def pbrAudio_physics(config_file: str, status_file: str):
    from pbrAudioCommon import EntityManager
    from physicsSolver import physicsEngine
    em = EntityManager(config_file)
    phys = physicsEngine(em)
    phys.bake()

    # Write completion status
    with open(status_file, 'w') as f:
        f.write("100")

    return {"processed": True}

@run_async
def pbrAudio_prebake(config_file: str, status_file: str):
    from pbrAudioCommon import EntityManager
    from rigidBody import rigidBodyEngine
    em = EntityManager(config_file)
    rbs = rigidBodyEngine(em)
    rbs.prebake()

    # Write completion status
    with open(status_file, 'w') as f:
        f.write("100")

    return {"processed": True}

@run_async
def pbrAudio_bake(config_file: str, status_file: str):
    from pbrAudioCommon import EntityManager
    from rigidBody import rigidBodyEngine
    em = EntityManager(config_file)
    rbs = rigidBodyEngine(em)
    rbs.bake()

    # Write completion status
    with open(status_file, 'w') as f:
        f.write("100")

    return {"processed": True}

@run_async
def pbrAudio_fracture(config_file: str, status_file: str):
    from pbrAudioCommon import EntityManager
    from fractureSound import fractureEngine
    em = EntityManager(config_file)
    fract = fractureEngine(em)
    fract.bake()

    # Write completion status
    with open(status_file, 'w') as f:
        f.write("100")

    return {"processed": True}

classes = []

class PBRAUDIO_OT_fracture(Operator):
    bl_idname = "scene.pbraudio_fracture"
    bl_label = "BakeFracture"
    bl_description = "Bake of fracture data for sound synthesis"
    bl_options = {'REGISTER', 'UNDO'}

#    def update_progress(self, scene, status_file):
#        """Update progress from status file"""
#        if os.path.exists(status_file):
#            try:
#                with open(status_file, 'r') as f:
#                    progress = f.read().strip()
#                    if progress:
#                        scene.pbraudio.status_progress = float(progress) / 100
#                return True
#            except:
#                pass
#        return False
#
#    def check_completion(self, scene, process, status_file):
#        """Update UI"""
#        for area in bpy.context.screen.areas:
#            area.tag_redraw()
#        """Check if the process has completed"""
#        if not process.is_alive():
#            # Process finished
#            scene.pbraudio.shader_processing = False
##            scene.pbraudio.fracture = True
#            scene.pbraudio.collision_collection['fracture'] = True
#            scene.pbraudio.status_progress = 1.0
#            self.report({'INFO'}, "Baking of fracture data for sound synthesis completed")
#            return None
#        else:
#            # Update progress
#            self.update_progress(scene, status_file)
#            # Continue timer
#            return 1.0

    def execute(self, context):
        scene = context.scene
        if not scene.pbraudio.collision_collection['fracture']:
#            if not scene.pbraudio.bake:
#                bpy.ops.scene.pbraudio_bake('EXEC_DEFAULT')
            # Start async processing
            scene.pbraudio.shader_processing = True
            scene.pbraudio.status_progress = 0.0
            export_path = f"{scene.pbraudio.cache_path}"
            if scene.pbraudio.cache_path.startswith('//'):
                export_path = f"{bpy.path.abspath(scene.pbraudio.cache_path)}"
            config_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/config.json"
            status_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/status/fractureEngine/bake"
            try:
                process = pbrAudio_fracture(config_file, status_file)
                # Monitor completion - use standalone function with scene name instead of reference
                scene_name = scene.name
                bpy.app.timers.register(lambda sn=scene_name, b='fracture', p=process, sf=status_file: _check_process_completion(sn, b, p, sf), first_interval=1.0)
#                # Monitor completion
#                bpy.app.timers.register(lambda: self.check_completion(scene, process, status_file), first_interval=1.0)
                self.report({'INFO'}, "Bake of fracture data for sound synthesis started")
            except:
                scene.pbraudio.shader_processing = False
                scene.pbraudio.collision_collection['fracture'] = False
                return {'CANCELLED'}

        return {'FINISHED'}

classes.append(PBRAUDIO_OT_fracture)

class PBRAUDIO_OT_bake(Operator):
    bl_idname = "scene.pbraudio_bake"
    bl_label = "Bake"
    bl_description = "Bake of prebaked data for sound synthesis"
    bl_options = {'REGISTER', 'UNDO'}

#    def update_progress(self, scene, status_file):
#        """Update progress from status file"""
#        if os.path.exists(status_file):
#            try:
#                with open(status_file, 'r') as f:
#                    progress = f.read().strip()
#                    if progress:
#                        scene.pbraudio.status_progress = float(progress) / 100
#                return True
#            except:
#                pass
#        return False

#    def check_completion(self, scene, process, status_file):
#        """Update UI"""
#        for area in bpy.context.screen.areas:
#            area.tag_redraw()
#        """Check if the process has completed"""
#        if not process.is_alive():
#            # Process finished
#            scene.pbraudio.shader_processing = False
##            scene.pbraudio.bake = True
#            scene.pbraudio.collision_collection['bake'] = True
#            scene.pbraudio.status_progress = 1.0
##            self.report({'INFO'}, "Baking of prebaked data for sound synthesis completed")
#            return None
#        else:
#            # Update progress
#            self.update_progress(scene, status_file)
#            # Continue timer
#            return 1.0

    def execute(self, context):
        scene = context.scene
        if not scene.pbraudio.collision_collection['bake']:
#        if hasattr(scene.pbraudio, 'bake') and not scene.pbraudio.bake and scene.pbraudio.collision_collection['is_valid']:
#            if not scene.pbraudio.prebake:
#                bpy.ops.scene.pbraudio_prebake('EXEC_DEFAULT')
            # Start async processing
            scene.pbraudio.shader_processing = True
            scene.pbraudio.status_progress = 0.0
            export_path = f"{scene.pbraudio.cache_path}"
            if scene.pbraudio.cache_path.startswith('//'):
                export_path = f"{bpy.path.abspath(scene.pbraudio.cache_path)}"
            config_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/config.json"
            status_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/status/rigidBodyEngine/bake"
            try:
                process = pbrAudio_bake(config_file, status_file)
                # Monitor completion - use standalone function with scene name instead of reference
                scene_name = scene.name
                bpy.app.timers.register(lambda sn=scene_name, b='bake', p=process, sf=status_file: _check_process_completion(sn, b, p, sf), first_interval=1.0)
#                # Monitor completion
#                bpy.app.timers.register(lambda: self.check_completion(scene, process, status_file), first_interval=1.0)
                self.report({'INFO'}, "Bake of prebaked data for sound synthesis started")
            except:
                scene.pbraudio.shader_processing = False
                scene.pbraudio.collision_collection['bake'] = False
                return {'CANCELLED'}
        return {'FINISHED'}

classes.append(PBRAUDIO_OT_bake)

class PBRAUDIO_OT_prebake(Operator):
    bl_idname = "scene.pbraudio_prebake"
    bl_label = "PreBake"
    bl_description = "PreBake baked physics dynamics for sound synthesis"
    bl_options = {'REGISTER', 'UNDO'}

#    def update_progress(self, scene, status_file):
#        """Update progress from status file"""
#        if os.path.exists(status_file):
#            try:
#                with open(status_file, 'r') as f:
#                    progress = f.read().strip()
#                    if progress:
#                        scene.pbraudio.status_progress = float(progress) / 100
#                return True
#            except:
#                pass
#        return False
#
#    def check_completion(self, scene, process, status_file):
#        """Update UI"""
#        for area in bpy.context.screen.areas:
#            area.tag_redraw()
#        """Check if the process has completed"""
#        if not process.is_alive():
#            # Process finished
#            scene.pbraudio.shader_processing = False
##            scene.pbraudio.prebake = True
#            scene.pbraudio.collision_collection['prebake'] = True
#            scene.pbraudio.status_progress = 1.0
#            self.report({'INFO'}, "Baking of prebaked data for sound synthesis completed")
#            return None
#        else:
#            # Update progress
#            self.update_progress(scene, status_file)
#            # Continue timer
#            return 1.0

    def execute(self, context):
        scene = context.scene
        if not scene.pbraudio.collision_collection['prebake']:
#        if hasattr(scene.pbraudio, 'prebake') and not scene.pbraudio.prebake and scene.pbraudio.collision_collection['is_valid']:
#            if not scene.pbraudio.physics:
#                bpy.ops.scene.pbraudio_physics('EXEC_DEFAULT')
            # Start async processing
            scene.pbraudio.shader_processing = True
            scene.pbraudio.status_progress = 0.0
            export_path = f"{scene.pbraudio.cache_path}"
            if scene.pbraudio.cache_path.startswith('//'):
                export_path = f"{bpy.path.abspath(scene.pbraudio.cache_path)}"
            config_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/config.json"
            status_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/status/rigidBodyEngine/prebake"
            try:
                process = pbrAudio_prebake(config_file, status_file)
                # Monitor completion - use standalone function with scene name instead of reference
                scene_name = scene.name
                bpy.app.timers.register(lambda sn=scene_name, b='prebake', p=process, sf=status_file: _check_process_completion(sn, b, p, sf), first_interval=1.0)
#                # Monitor completion
#                bpy.app.timers.register(lambda: self.check_completion(scene, process, status_file), first_interval=1.0)
                self.report({'INFO'}, "Prebaking of baked physics dynamics for sound synthesis started")
            except:
                scene.pbraudio.shader_processing = False
                scene.pbraudio.collision_collection['prebake'] = False
                return {'CANCELLED'}
        return {'FINISHED'}

classes.append(PBRAUDIO_OT_prebake)

class PBRAUDIO_OT_physics(Operator):
    bl_idname = "scene.pbraudio_physics"
    bl_label = "BakePhysics"
    bl_description = "Bake physics"
    bl_options = {'REGISTER', 'UNDO'}

#    def update_progress(self, scene, status_file):
#        """Update progress from status file"""
#        if os.path.exists(status_file):
#            try:
#                with open(status_file, 'r') as f:
#                    progress = f.read().strip()
#                    if progress:
#                        scene.pbraudio.status_progress = 0.5 + (float(progress) / 100)
#                return True
#            except:
#                pass
#        return False

#    def check_completion(self, scene, process, status_file):
#        """Update UI"""
#        for area in bpy.context.screen.areas:
#            area.tag_redraw()
#        """Check if the process has completed"""
#        if not process.is_alive():
#            # Process finished
#            scene.pbraudio.shader_processing = False
##            scene.pbraudio.physics = True
#            scene.pbraudio.collision_collection['physics'] = True
#            scene.pbraudio.cache_status = True
#            scene.pbraudio.status_progress = 1.0
#            self.report({'INFO'}, "Physics dynamics bake processing completed")
#            return None
#        else:
#            # Update progress
#            self.update_progress(scene, status_file)
#            # Continue timer
#            return 1.0

#    def compute_object_hash(self, obj):
#        """Compute a unique hash of the object"""
#        scene = bpy.context.scene
#        hash_input = []
#
#        # Include object name
#        hash_input.append(obj.name)
#
#        # Include relative object shape geometry
#        current_frame = scene.frame_current
#        scene.frame_set(1)
#        # Get evaluated object (for modifiers and animation)
#        depsgraph = bpy.context.evaluated_depsgraph_get()
#        eval_obj = obj.evaluated_get(depsgraph)
#        mesh = eval_obj.to_mesh()
#
#        verts_local = np.zeros((len(mesh.vertices), 3), dtype=np.float32)
#        for i, vert in enumerate(mesh.vertices):
#            co = vert.co
#            verts_local[i] = [co.x, co.y, co.z]
#
#        eval_obj.to_mesh_clear()
#        scene.frame_set(current_frame)
#
#        hash_input.append(verts_local.tolist())
#
#        # Include acoustic shader
#        acoustic_shader = CollisionExporter(scene).get_acoustic_properties_from_material(obj)
#        # remove collision specific properties from acoustic shader
#        remove_key(acoustic_shader, "failure_stress")
#        hash_input.append(acoustic_shader)
#
#        # Include pbrAudio properties that affect hash
#        hash_input.append(str(obj.pbraudio.ground))
#        hash_input.append(str(obj.pbraudio.proxy))
#        hash_input.append(str(obj.pbraudio.proxy_type))
#        hash_input.append(str(obj.pbraudio.resonance_modes))
#
#        # Create hash
#        hash_str = json.dumps(hash_input, sort_keys=True)
#        return hashlib.sha256(hash_str.encode()).hexdigest()
#
#    def compute_collision_hash(self, context):
#        """Compute a hash of the collision collection state"""
#        scene = context.scene
#        if not scene.pbraudio.collision_collection:
#            return ""
#
#        hash_input = []
#
#        # Include collection name
#        hash_input.append(scene.pbraudio.collision_collection.name_full)
#
#        # Include all object names and their properties
#        for obj in scene.pbraudio.collision_collection.objects:
#            hash_input.append(obj.name)
#            hash_input.append(str(obj.type))
#            obj.pbraudio.hash = self.compute_object_hash(obj)
#
#            # Include pbrAudio properties that affect cache
#            if hasattr(obj, 'pbraudio'):
#                hash_input.append(str(obj.pbraudio.stochastic_variation))
#                hash_input.append(str(obj.pbraudio.ground))
#                hash_input.append(str(obj.pbraudio.resonance))
#                hash_input.append(str(obj.pbraudio.resonance_modes))
#                hash_input.append(str(obj.pbraudio.connected))
#                hash_input.append(str(obj.pbraudio.fractured))
#                hash_input.append(str(obj.pbraudio.proxy))
#                hash_input.append(str(obj.pbraudio.proxy_type))
#                hash_input.append(str(obj.pbraudio.hash))
#
#        # Include scene animation range
#        hash_input.append(scene.pbraudio.modal_modes)
#        hash_input.append(scene.pbraudio.enable_audio_forces_postprocess)
#        hash_input.append(scene.pbraudio.enable_synth_postprocess)
#
#        # Create hash
#        hash_str = json.dumps(hash_input, sort_keys=True)
#        return hashlib.sha256(hash_str.encode()).hexdigest()

    def execute(self, context):
        scene = context.scene
        if hasattr(scene.pbraudio, 'physics'):
#            if not scene.pbraudio.physics:
            if not scene.pbraudio.collision_collection['physics']:
#                cache_hash = self.compute_collision_hash(context)
                cache_hash = compute_collision_hash(context)
                self.report({'INFO'}, cache_hash)
                if not scene.pbraudio.collision_collection['cache_hash'] == cache_hash and len(scene.pbraudio.collision_collection.objects.values()) == 0:
                    return {'CANCELLED'}
                decimals = 18
                fps = scene.render.fps
                fps_base = scene.render.fps_base
                start_frame = scene.frame_start
                end_frame = scene.frame_end

#                bpy.ops.object.select_all(action='SELECT')
#                bpy.ops.object.select_all(action='DESELECT')

                self.report({'INFO'}, "Physics dynamics bake processing started")
                # Create exporter
                if scene.pbraudio.collision_collection['is_valid'] and not scene.pbraudio.collision_collection['physics']:
                    scene.pbraudio.shader_processing = True
                    scene.pbraudio.status_progress = 0.0
                    exporter = CollisionExporter(scene=scene, decimals=decimals)
                    progress_step = 0.5 / len(scene.pbraudio.collision_collection.objects.values())
                    for obj in scene.pbraudio.collision_collection.objects.values():
                        # Export animation
                        scene.pbraudio.status_progress += progress_step
                        exporter.export_animation(obj, start_frame, end_frame)
                        obj.select_set(False)

                    # Save config
                    exporter.save_config()

                    # Start async processing
                    export_path = f"{scene.pbraudio.cache_path}"
                    if scene.pbraudio.cache_path.startswith('//'):
                        export_path = f"{bpy.path.abspath(scene.pbraudio.cache_path)}"
                    config_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/config.json"
                    status_file = f"{export_path}/{scene.pbraudio.collision_collection.name_full}/status/physicsEngine/bake"
                    try:
                        process = pbrAudio_physics(config_file, status_file)
                        # Monitor completion - use standalone function with scene name instead of reference
                        scene_name = scene.name
                        bpy.app.timers.register(lambda sn=scene_name, b='physics', p=process, sf=status_file: _check_process_completion(sn, b, p, sf), first_interval=1.0)

#                        process = pbrAudio_physics(config_file, status_file)
#                        # Monitor completion
#                        bpy.app.timers.register(lambda: self.check_completion(scene, process, status_file), first_interval=1.0)
                        self.report({'INFO'}, "Physics rev-eng of animation for sound synthesis started")
                    except:
                        scene.pbraudio.shader_processing = False
                        scene.pbraudio.collision_collection['physics'] = True
                        self.report({'ERROR'}, f"Failed to start physics processing: {str(e)}")
                        return {'CANCELLED'}

        return {'FINISHED'}

classes.append(PBRAUDIO_OT_physics)

class PBRAUDIO_OT_clear_coll_cache(Operator):
    bl_idname = "scene.pbraudio_clear_coll_cache"
    bl_label = "Clear Collision Cache"
    bl_description = "Clear Collision Cache"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        collision_collection = scene.pbraudio.collision_collection
        if collision_collection is not None and 'is_valid' in collision_collection.keys():
                # Invalidate collision cache
                import shutil
                collision_cache_path = collision_collection['cache_path']
                if os.path.exists(collision_cache_path):
                    if collision_cache_path.startswith('//'):
                        collision_cache_path = f"{bpy.path.abspath(collision_cache_path)}"
                    shutil.rmtree(collision_cache_path)
                del collision_collection['cache_path']
                del collision_collection['cache_hash']
                del collision_collection['is_valid']
                del collision_collection['physics']
                del collision_collection['prebake']
                del collision_collection['bake']
                del collision_collection['fracture']
                collection_name = scene.pbraudio.collision_collection.name_full 
                scene.pbraudio.collision_collection = None
                self.report({'INFO'}, f"Collision cache for {collection_name} cleared")
        return {'FINISHED'}

classes.append(PBRAUDIO_OT_clear_coll_cache)

class PBRAUDIO_OT_clear_cache(Operator):
    bl_idname = "scene.pbraudio_clear_cache"
    bl_label = "Clear Cache"
    bl_description = "Clear Collision Cache"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        scene = context.scene
        if hasattr(scene.pbraudio, 'cache_status'):
            if scene.pbraudio.cache_status:
#                scene.pbraudio.bake = False
#                scene.pbraudio.prebake = False
#                scene.pbraudio.physics = False
                scene.pbraudio.cache_status = False
                scene.pbraudio.status_progress = 1
                scene.pbraudio.shader_processing = False
                self.report({'INFO'}, f"pbrAudio cache cleared")
        return {'FINISHED'}

classes.append(PBRAUDIO_OT_clear_cache)
