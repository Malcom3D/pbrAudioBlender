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
import shutil
import hashlib
import multiprocessing
from functools import wraps
from bpy.types import Operator

from ..exporter.collision_exporter import CollisionExporter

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

    entity_manager.dump()      # delta flush
    # Optional: shrink hot cache between phases
    entity_manager._hot.clear()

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

    entity_manager.dump()      # delta flush
    # Optional: shrink hot cache between phases
    entity_manager._hot.clear()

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

    entity_manager.dump()      # delta flush
    # Optional: shrink hot cache between phases
    entity_manager._hot.clear()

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

    entity_manager.dump()      # delta flush
    # Optional: shrink hot cache between phases
    entity_manager._hot.clear()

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

            objs_list = [] 
            for obj in scene.pbraudio.collision_collection.objects:
                objs_list += [obj]

            for obj in objs_list:
                if len(obj.children) == 0:
                    self.report({'INFO'}, f"Adding mesh object source for {obj.name}")
                    bpy.ops.object.pbraudio_add_object_source(object_name=obj.name)
                else:
                    for child in obj.children:
                        if hasattr(child, 'pbraudio') and child.pbraudio.source_type == 'OBJECT' and not child.pbraudio.hash == obj.pbraudio.hash:
                            self.report({'INFO'}, f"Adding mesh object source for {obj.name}")
                            bpy.ops.object.pbraudio_add_object_source(object_name=obj.name)
        self.report({'INFO'}, "Bake of prebaked data for sound synthesis completed")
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

    def compute_collision_hash(self, context):
        """Compute a hash of the collision collection state"""
        scene = context.scene
        if not scene.pbraudio.collision_collection:
            return ""

        hash_input = []

        # Include collection name
        hash_input.append(scene.pbraudio.collision_collection.name_full)

        # Include all object names and their properties
        for obj in scene.pbraudio.collision_collection.objects:
            hash_input.append(obj.name)
            hash_input.append(str(obj.type))

            # Include pbrAudio properties that affect cache
            if hasattr(obj, 'pbraudio'):
                hash_input.append(str(obj.pbraudio.stochastic_variation))
                hash_input.append(str(obj.pbraudio.ground))
                hash_input.append(str(obj.pbraudio.resonance))
                hash_input.append(str(obj.pbraudio.resonance_modes))
                hash_input.append(str(obj.pbraudio.connected))
                hash_input.append(str(obj.pbraudio.fractured))
                hash_input.append(str(obj.pbraudio.proxy))
                hash_input.append(str(obj.pbraudio.proxy_type))

        # Include scene animation range
        hash_input.append(scene.pbraudio.modal_modes)
        hash_input.append(scene.pbraudio.enable_audio_forces_postprocess)
        hash_input.append(scene.pbraudio.enable_synth_postprocess)

        # Create hash
        hash_str = json.dumps(hash_input, sort_keys=True)
        return hashlib.sha256(hash_str.encode()).hexdigest()

    def execute(self, context):
        scene = context.scene
        if hasattr(scene.pbraudio, 'physics'):
#            if not scene.pbraudio.physics:
            if not scene.pbraudio.collision_collection['physics']:
                cache_hash = self.compute_collision_hash(context)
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

    def clean_storage(self, context):
        scene = context.scene
        collision_collection = scene.pbraudio.collision_collection

        collision_cache_path = collision_collection['cache_path'] if collision_collection is not None else ''
        if collision_cache_path.startswith('//'):
            collision_cache_path = f"{bpy.path.abspath(collision_cache_path)}"
        if os.path.exists(collision_cache_path):
            if os.path.exists(f'{collision_cache_path}/config.json'):
                # Remove collision from pbrAudioStorage
                from pbrAudioCommon import EntityManager
                from pbrAudioStorage import StorageEngine
                config_file = f'{collision_cache_path}/config.json'
                em = EntityManager(config_file)
                storage_engine = StorageEngine(em)
                storage_engine.delete(f'/{collision_collection.name}')
                storage_engine._backend.del_schema(collection=collision_collection.name)
                storage_engine._backend.close_all()
                em.close()
   
            # Remove collision cache dir
            import shutil
            shutil.rmtree(collision_cache_path)

    def execute(self, context):
        scene = context.scene

        collision_collection = scene.pbraudio.collision_collection
        if collision_collection is not None:
            collection_name = scene.pbraudio.collision_collection.name_full 

            # remove baked source
            collision_objs = [obj for obj in collision_collection.all_objects.values()]
            for obj in collision_objs:
                if not obj.type == 'EMPTY':
                    childrens = obj.children
                    if not len(childrens) == 0:
                        for children in childrens:
                            if children.type == 'EMPTY' and hasattr(children.pbraudio, 'source') and children.pbraudio.source_type in ['OBJECT', 'FRACTURE', 'PARTICLES']:
                                bpy.data.objects.remove(children, do_unlink=True)
                                collision_objs.remove(children) if children in collision_objs else None

                # Remove collision cache path
                self.clean_storage(context)

                # Invalidate collision cache
                collsion_properties = [prop for prop in collision_collection.keys()]
                for property in collsion_properties:
                    if property in ['cache_path', 'cache_hash', 'is_valid', 'physics', 'prebake', 'bake', 'fracture', 'hi_res_face2face', 'samples_per_face']:
                        del collision_collection[property]

#                del collision_collection['cache_path']
#                del collision_collection['cache_hash']
#                del collision_collection['is_valid']
#                del collision_collection['physics']
#                del collision_collection['prebake']
#                del collision_collection['bake']
#                del collision_collection['fracture']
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
                if scene.pbraudio.collision_collection is not None:
                    bpy.ops.scene.pbraudio_clear_coll_cache()
                # remove all object, fracture and particle sources
                for obj in bpy.data.objects:
                    if obj.type == 'EMPTY' and hasattr(obj.pbraudio, 'source') and obj.pbraudio.source_type in ['OBJECT', 'FRACTURE', 'PARTICLES']:
                        bpy.data.objects.remove(obj, do_unlink=True)
#                scene.pbraudio.bake = False
#                scene.pbraudio.prebake = False
#                scene.pbraudio.physics = False
                scene.pbraudio.cache_status = False
                scene.pbraudio.status_progress = 1
                scene.pbraudio.shader_processing = False
                cache_path = f"{scene.pbraudio.cache_path}"
                if cache_path.startswith('//'): 
                    cache_path = f"{bpy.path.abspath(cache_path)}"
                if os.path.exists(cache_path):
                    shutil.rmtree(cache_path)
                self.report({'INFO'}, f"pbrAudio cache cleared")
        return {'FINISHED'}

classes.append(PBRAUDIO_OT_clear_cache)
